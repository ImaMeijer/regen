#!/usr/bin/env bash
# Zet de backend uit deze repo op de server en herstart hem. Vanaf de laptop (Git Bash):
#   bash backend/deploy/deploy.sh [gebruiker@server]
# Het adres van de server staat niet in de repo (die is openbaar): het komt uit het eerste argument, uit REGEN_HOST,
# of uit backend/deploy/server.local (één regel, gebruiker@adres; staat in .gitignore). De sleutel staat standaard in
# ~/.ssh/regen_server (anders: SSH_KEY=pad).
# Sinds iteratie 1 van het QA-rapport (6 december 2026):
# - alleen gecommitte code: de backendmap moet schoon zijn (anders ALLOW_DIRTY=1), en de server krijgt de commit
#   in /opt/regen/app/VERSIE, die /health als "version" toont;
# - eerst de backendtests (overslaan met SKIP_TESTS=1);
# - na de herstart moet /health op de server binnen 90 s antwoorden (200, of 503 als het vóór de uitrol ook 503 was);
#   lukt dat niet, dan zet het script de vorige versie (app.old) terug en stopt met een fout;
# - de timers voor de hartslag (elke 5 minuten) en de reservekopie (elke nacht) gaan mee;
# - sinds 7 december 2026 ook de kopie naar R2 (regen-kopie-buiten, start na de reservekopie), restic en
#   regen-kopiesleutels.
set -euo pipefail
cd "$(dirname "$0")/.."
HERE=$(pwd)
HOST=${1:-${REGEN_HOST:-}}
if [ -z "$HOST" ] && [ -f deploy/server.local ]; then HOST=$(tr -d '[:space:]' < deploy/server.local); fi
[ -n "$HOST" ] || { echo "Geen server: geef gebruiker@adres mee, zet REGEN_HOST, of zet het in backend/deploy/server.local"; exit 1; }
KEY=${SSH_KEY:-$HOME/.ssh/regen_server}

if [ "${ALLOW_DIRTY:-0}" != 1 ] && [ -n "$(git status --porcelain -- .)" ]; then
  echo "De backendmap heeft wijzigingen die niet gecommit zijn; commit eerst (of ALLOW_DIRTY=1)."; git status --short -- .; exit 1
fi
VERSIE="$(git rev-parse --short HEAD)$( [ -n "$(git status --porcelain -- .)" ] && echo '-gewijzigd') $(date -u +%Y-%m-%dT%H:%MZ)"

if [ "${SKIP_TESTS:-0}" != 1 ]; then
  echo "== backendtests"
  "${PYTHON:-python}" -m pytest -q
fi

echo "== uitrollen: $VERSIE"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
printf '%s\n' "$VERSIE" > "$TMP/VERSIE"
tar --exclude='__pycache__' --exclude='*.local' -czf "$TMP/app.tgz" pyproject.toml README.md regen_backend deploy -C "$TMP" VERSIE

scp -q -i "$KEY" -o BatchMode=yes "$TMP/app.tgz" "$HOST:/tmp/regen-app.tgz"
ssh -i "$KEY" -o BatchMode=yes "$HOST" 'bash -s' <<'REMOTE'
set -euo pipefail
health() { curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:8080/health || true; }
before=$(health)
rm -rf /opt/regen/app.new && mkdir -p /opt/regen/app.new
tar -xzf /tmp/regen-app.tgz -C /opt/regen/app.new && rm -f /tmp/regen-app.tgz
rm -rf /opt/regen/app.old; [ -d /opt/regen/app ] && mv /opt/regen/app /opt/regen/app.old; mv /opt/regen/app.new /opt/regen/app
command -v restic >/dev/null || { apt-get update -q >/dev/null && DEBIAN_FRONTEND=noninteractive apt-get install -y -q restic >/dev/null; }
install_app() {
  /opt/regen/venv/bin/pip install -q /opt/regen/app
  /opt/regen/venv/bin/pip install -q --force-reinstall --no-deps /opt/regen/app
  for u in regen-backend.service regen-modellen.service regen-hartslag.service regen-hartslag.timer regen-reservekopie.service regen-reservekopie.timer regen-kopie-buiten.service; do
    [ -f "/opt/regen/app/deploy/$u" ] && install -m 644 "/opt/regen/app/deploy/$u" "/etc/systemd/system/$u"
  done
  install -m 750 /opt/regen/app/deploy/regen-sleutels /usr/local/sbin/regen-sleutels
  [ -f /opt/regen/app/deploy/regen-kopiesleutels ] && install -m 750 /opt/regen/app/deploy/regen-kopiesleutels /usr/local/sbin/regen-kopiesleutels
  systemctl daemon-reload
  systemctl enable regen-backend regen-modellen >/dev/null 2>&1
  for t in regen-hartslag.timer regen-reservekopie.timer; do
    [ -f "/etc/systemd/system/$t" ] && systemctl enable --now "$t" >/dev/null 2>&1
  done
  systemctl restart regen-backend regen-modellen
}
install_app
ok=0
for i in $(seq 1 30); do
  sleep 3
  code=$(health)
  if [ "$code" = 200 ] || { [ "$code" = 503 ] && [ "$before" = 503 ]; }; then ok=1; break; fi
done
if [ "$ok" != 1 ]; then
  echo "FOUT: /health antwoordt niet goed na de uitrol (laatst: '${code:-}', ervoor: '$before'). De vorige versie gaat terug."
  journalctl -u regen-backend -n 30 --no-pager || true
  if [ -d /opt/regen/app.old ]; then
    rm -rf /opt/regen/app.failed; mv /opt/regen/app /opt/regen/app.failed; mv /opt/regen/app.old /opt/regen/app
    install_app
    sleep 8
    echo "teruggezet: /health $(health), versie $(cat /opt/regen/app/VERSIE 2>/dev/null || echo onbekend)"
  fi
  exit 1
fi
echo "regen-backend: $(systemctl is-active regen-backend), regen-modellen: $(systemctl is-active regen-modellen), /health $code (ervoor $before)"
echo "versie: $(cat /opt/regen/app/VERSIE)"
systemctl list-timers --no-pager 'regen-*' | head -5 || true
REMOTE
