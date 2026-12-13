#!/bin/bash
set -euo pipefail
umask 077
cd /opt/ecoraee
(umask 022; /opt/ecoraee/.venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt)
chmod -R a+rX /opt/ecoraee/.venv
export AWS_REGION ECORAEE_DB_HOST ECORAEE_DB_CA ECORAEE_EVIDENCE_BUCKET ECORAEE_AUTH_SHA256 ECORAEE_BOOTSTRAP_SECRET ECORAEE_MIGRATION_FILE
export ECORAEE_DB_CA=/opt/ecoraee/rds-ca.pem
export ECORAEE_MIGRATION_FILE=/opt/ecoraee/migration.json
if [[ -f "$ECORAEE_MIGRATION_FILE" ]]; then
    /opt/ecoraee/.venv/bin/python bootstrap.py
    rm -f "$ECORAEE_MIGRATION_FILE"
fi
{
  printf 'AWS_REGION=%s\n' "$AWS_REGION"
  printf 'ECORAEE_DB_HOST=%s\n' "$ECORAEE_DB_HOST"
  printf 'ECORAEE_DB_CA=%s\n' "$ECORAEE_DB_CA"
  printf 'ECORAEE_EVIDENCE_BUCKET=%s\n' "$ECORAEE_EVIDENCE_BUCKET"
  printf 'ECORAEE_AUTH_SHA256=%s\n' "$ECORAEE_AUTH_SHA256"
} > /etc/ecoraee.env
chmod 600 /etc/ecoraee.env
chmod 755 /opt/ecoraee
chmod 644 /opt/ecoraee/*.py /opt/ecoraee/*.sql /opt/ecoraee/rds-ca.pem
cat > /etc/systemd/system/ecoraee.service <<'UNIT'
[Unit]
Description=EcoRAEE Cloud API
After=network-online.target
Wants=network-online.target
[Service]
Type=simple
User=ecoraee
WorkingDirectory=/opt/ecoraee
EnvironmentFile=/etc/ecoraee.env
ExecStart=/opt/ecoraee/.venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000 --no-proxy-headers
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
[Install]
WantedBy=multi-user.target
UNIT
chmod 644 /etc/systemd/system/ecoraee.service
systemctl daemon-reload
systemctl enable ecoraee
systemctl restart ecoraee
for attempt in {1..30}; do
    if curl --silent --fail http://127.0.0.1:8000/api/openapi.json >/dev/null; then
        systemctl is-active ecoraee
        exit 0
    fi
    sleep 2
done
journalctl -u ecoraee -n 30 --no-pager
exit 1


