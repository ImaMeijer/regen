#!/usr/bin/env bash
# Zet het eigen regenmodel (beslisbomen en netwerk samen) op de server als losse dienst regen-nowcast. Vanaf de laptop:
#   bash backend/deploy/nowcast-uitrollen.sh
# De app en zijn diensten blijven ongemoeid (die gaan met deploy.sh). Alleen gecommitte code gaat mee. De modelbestanden
# staan niet in git: tools/nowcast_server.py invoer zet ze klaar en vergelijkt ze met de vastgelegde controlegetallen.
# De eerste keer installeert de server de software uit nowcast-eisen.txt (±1 GB schijf) in een eigen omgeving.
set -euo pipefail
cd "$(dirname "$0")/.."
HOST=${REGEN_HOST:-$(tr -d '[:space:]' < deploy/server.local)}
KEY=${SSH_KEY:-$HOME/.ssh/regen_server}
if [ -n "$(git status --porcelain -- .)" ]; then echo "De backendmap heeft wijzigingen die niet gecommit zijn."; git status --short -- .; exit 1; fi

"${PYTHON:-python}" -I tools/nowcast_server.py invoer
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/code/backend/tools" "$TMP/code/backend/deploy"
cp ../kaart.js "$TMP/code/"
cp -r regen_backend "$TMP/code/backend/"
for m in meet_nowcast nowcast_archief nowcast_extra_a nowcast_extra_b nowcast_fasec nowcast_harmonie nowcast_kenmerken nowcast_kern \
         nowcast_live nowcast_menging nowcast_netwerk nowcast_server; do cp "tools/$m.py" "$TMP/code/backend/tools/"; done
cp deploy/nowcast-eisen.txt deploy/regen-nowcast.service "$TMP/code/backend/deploy/"
echo "$(git rev-parse --short HEAD) $(date -u +%Y-%m-%dT%H:%MZ)" > "$TMP/code/VERSIE"
tar --exclude='__pycache__' -czf "$TMP/nowcast.tgz" -C "$TMP" code -C "$(pwd)/data/onderzoek" server
echo "== naar de server: $(du -m "$TMP/nowcast.tgz" | cut -f1) MB, versie $(cat "$TMP/code/VERSIE")"
scp -q -i "$KEY" -o BatchMode=yes "$TMP/nowcast.tgz" "$HOST:/tmp/regen-nowcast.tgz"
ssh -i "$KEY" -o BatchMode=yes "$HOST" 'bash -s' <<'REMOTE'
set -euo pipefail
DATA=/var/lib/regen/nowcast
rm -rf /opt/regen/nowcast.new && mkdir -p /opt/regen/nowcast.new
tar --no-same-owner -xzf /tmp/regen-nowcast.tgz -C /opt/regen/nowcast.new && rm -f /tmp/regen-nowcast.tgz
[ -x /opt/regen/venv-nowcast/bin/python ] || python3 -m venv /opt/regen/venv-nowcast
echo "== software (de eerste keer een paar minuten)"
nice -n 15 ionice -c 3 /opt/regen/venv-nowcast/bin/pip install -q --no-cache-dir -r /opt/regen/nowcast.new/code/backend/deploy/nowcast-eisen.txt
nice -n 15 ionice -c 3 /opt/regen/venv-nowcast/bin/pip install -q --no-cache-dir --no-deps pysteps==2.1.0
systemctl stop regen-nowcast 2>/dev/null || true
install -d -o regen -g regen -m 750 "$DATA"
cp -r /opt/regen/nowcast.new/server/. "$DATA/"          # alleen de invoer; uitkomst/ en de HARMONIE-map blijven staan
chown -R regen:regen "$DATA"
rm -rf /opt/regen/nowcast.old; [ -d /opt/regen/nowcast ] && mv /opt/regen/nowcast /opt/regen/nowcast.old
mv /opt/regen/nowcast.new/code /opt/regen/nowcast && rm -rf /opt/regen/nowcast.new
chmod -R a+rX /opt/regen/nowcast
install -m 644 /opt/regen/nowcast/backend/deploy/regen-nowcast.service /etc/systemd/system/regen-nowcast.service
systemctl daemon-reload
systemctl enable -q regen-nowcast
systemctl restart regen-nowcast
sleep 5
echo "regen-nowcast: $(systemctl is-active regen-nowcast), versie $(cat /opt/regen/nowcast/VERSIE); de app: $(systemctl is-active regen-backend) $(systemctl is-active regen-modellen), /health $(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:8080/health || true)"
REMOTE
