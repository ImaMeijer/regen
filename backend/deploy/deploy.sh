#!/usr/bin/env bash
# Zet de backend uit deze repo op de server en herstart hem. Vanaf de laptop (Git Bash):
#   bash backend/deploy/deploy.sh [root@62.83.153.216]
# De sleutel staat standaard in ~/.ssh/regen_server (anders: SSH_KEY=pad bash backend/deploy/deploy.sh).
set -euo pipefail
HOST=${1:-root@62.83.153.216}
KEY=${SSH_KEY:-$HOME/.ssh/regen_server}
cd "$(dirname "$0")/.."

tar --exclude='__pycache__' -czf - pyproject.toml README.md regen_backend deploy | ssh -i "$KEY" -o BatchMode=yes "$HOST" '
set -e
rm -rf /opt/regen/app.new && mkdir -p /opt/regen/app.new
tar -xzf - -C /opt/regen/app.new
rm -rf /opt/regen/app.old; [ -d /opt/regen/app ] && mv /opt/regen/app /opt/regen/app.old; mv /opt/regen/app.new /opt/regen/app
/opt/regen/venv/bin/pip install -q /opt/regen/app
/opt/regen/venv/bin/pip install -q --force-reinstall --no-deps /opt/regen/app
install -m 644 /opt/regen/app/deploy/regen-backend.service /etc/systemd/system/regen-backend.service
install -m 644 /opt/regen/app/deploy/regen-modellen.service /etc/systemd/system/regen-modellen.service
install -m 750 /opt/regen/app/deploy/regen-sleutels /usr/local/sbin/regen-sleutels
systemctl daemon-reload
systemctl enable regen-backend regen-modellen >/dev/null 2>&1
systemctl restart regen-backend regen-modellen
sleep 4
echo "regen-backend: $(systemctl is-active regen-backend), regen-modellen: $(systemctl is-active regen-modellen)"
'
