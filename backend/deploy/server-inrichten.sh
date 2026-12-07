#!/usr/bin/env bash
# Richt een kale Ubuntu 24.04-server in voor de Regen-backend. Mag vaker draaien (doet dan alleen wat nog ontbreekt).
# Draai als root op de server:  bash server-inrichten.sh
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

echo "== systeem bijwerken"
apt-get update -q
apt-get -y -q -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold upgrade
apt-get install -y -q python3 python3-venv python3-pip ufw unattended-upgrades curl ca-certificates gnupg tzdata restic

echo "== tijdzone en naam"
timedatectl set-timezone Europe/Amsterdam
hostnamectl set-hostname regen-api

echo "== automatische beveiligingsupdates"
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF

echo "== SSH alleen met een sleutel"
cat > /etc/ssh/sshd_config.d/10-regen.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
EOF
sshd -t  # stopt het script bij een fout, voordat SSH herladen wordt
systemctl reload ssh 2>/dev/null || true

echo "== firewall: alleen SSH naar binnen (de app bereikt de server via Cloudflare Tunnel, een uitgaande verbinding)"
ufw allow 22/tcp
ufw default deny incoming
ufw default allow outgoing
ufw --force enable

echo "== gebruiker en mappen"
id regen >/dev/null 2>&1 || useradd --system --home-dir /opt/regen --shell /usr/sbin/nologin regen
install -d -o root -g root -m 755 /opt/regen
install -d -o regen -g regen -m 750 /var/lib/regen
install -d -o root -g regen -m 750 /etc/regen
[ -f /etc/regen/regen.env ] || install -o root -g regen -m 640 /dev/null /etc/regen/regen.env

echo "== Python-omgeving"
[ -x /opt/regen/venv/bin/python ] || python3 -m venv /opt/regen/venv
/opt/regen/venv/bin/pip install -q --upgrade pip

echo "== cloudflared (Cloudflare Tunnel)"
if ! command -v cloudflared >/dev/null; then
  install -d -m 755 /usr/share/keyrings
  curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg -o /usr/share/keyrings/cloudflare-main.gpg
  echo 'deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main' > /etc/apt/sources.list.d/cloudflared.list
  apt-get update -q
  apt-get install -y -q cloudflared
fi

echo "== klaar: $(. /etc/os-release; echo "$PRETTY_NAME"), $(python3 --version), $(cloudflared --version 2>&1 | head -1)"
