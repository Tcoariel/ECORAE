#!/bin/bash
set -euo pipefail
dnf install -y python3.11 python3.11-pip
id ecoraee >/dev/null 2>&1 || useradd --system --home-dir /opt/ecoraee --shell /sbin/nologin ecoraee
install -d -m 0755 /opt/ecoraee
python3.11 -m venv /opt/ecoraee/.venv
curl --fail --silent --show-error --retry 4 https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem -o /opt/ecoraee/rds-ca.pem

