# Microservicio evidencias de EcoRAEE Cloud. Se construye desde la raíz del repositorio:
#   docker build -f backend/evidencias/Dockerfile -t ecoraee-evidencias .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ECORAEE_DB_CA=/app/rds-ca.pem
WORKDIR /app
RUN useradd --system --no-create-home app

# Certificado de RDS para TLS verify-full.
ADD --chmod=644 https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem /app/rds-ca.pem

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Carpeta para evidencias cuando no hay bucket S3 (docker-compose).
RUN mkdir -p /datos/evidencias && chown app /datos/evidencias
COPY backend/comun ./comun
COPY backend/evidencias ./evidencias

USER app
EXPOSE 8000
CMD ["uvicorn", "evidencias.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-proxy-headers"]
