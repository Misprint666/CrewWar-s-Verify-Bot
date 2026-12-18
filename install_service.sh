#!/usr/bin/env bash
set -euo pipefail

BOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PI_USER="$(id -un)"
PYTHON_BIN="${BOT_DIR}/.venv/bin/python"

if [[ ! -x "${PYTHON_BIN}" ]]; then
  echo "Virtual environment not found at ${BOT_DIR}/.venv"
  echo "Run: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
  exit 1
fi

if [[ ! -f "${BOT_DIR}/.env" ]]; then
  echo ".env file not found. Create it from .env.example and add your Discord bot token."
  exit 1
fi

chmod 600 "${BOT_DIR}/.env"

sudo tee /etc/systemd/system/crewwar-verification.service >/dev/null <<EOF
[Unit]
Description=CrewWar Discord Membership Verification Bot
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=${PI_USER}
WorkingDirectory=${BOT_DIR}
EnvironmentFile=${BOT_DIR}/.env
ExecStart=${PYTHON_BIN} ${BOT_DIR}/bot.py
Restart=always
RestartSec=10
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now crewwar-verification.service

echo
echo "Service installed and started."
echo "Check status: sudo systemctl status crewwar-verification"
echo "View logs:    sudo journalctl -u crewwar-verification -f"
