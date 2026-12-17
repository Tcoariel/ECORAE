# Microservicio trazabilidad de EcoRAEE Cloud. Se construye desde la raíz del repositorio:
#   docker build -f backend/trazabilidad/Dockerfile -t ecoraee-trazabilidad .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ECORAEE_DB_CA=/app/rds-ca.pem
WORKDIR /app
RUN useradd --system --no-create-home app

# Certificado de RDS para TLS verify-full.
ADD --chmod=644 https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem /app/rds-ca.pem

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Scripts SQL: esta imagen también ejecuta la tarea de migraciones (python -m comun.bootstrap).
COPY database/01_esquema.sql database/02_reglas.sql database/03_vistas.sql database/04_datos.sql database/08_borrado_seguro.sql ./database/
COPY backend/comun ./comun
COPY backend/trazabilidad ./trazabilidad

USER app
EXPOSE 8000
CMD ["uvicorn", "trazabilidad.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-proxy-headers"]
