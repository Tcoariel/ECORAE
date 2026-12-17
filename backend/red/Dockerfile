# Microservicio red de EcoRAEE Cloud. Se construye desde la raíz del repositorio:
#   docker build -f backend/red/Dockerfile -t ecoraee-red .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ECORAEE_DB_CA=/app/rds-ca.pem
WORKDIR /app
RUN useradd --system --no-create-home app

# Certificado de RDS para TLS verify-full.
ADD --chmod=644 https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem /app/rds-ca.pem

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Algoritmo de flujo máximo (Edmonds-Karp) del módulo de Matemáticas Discretas.
COPY math/flujo.py ./
COPY backend/comun ./comun
COPY backend/red ./red

USER app
EXPOSE 8000
CMD ["uvicorn", "red.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-proxy-headers"]
