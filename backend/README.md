# Backend: 4 microservicios FastAPI

| Carpeta | Microservicio | Responsabilidad |
|---|---|---|
| `auth/` | Usuarios y autenticación | Login, logout, `/api/yo`, validación de tokens para los demás (`/interno/sesion`) |
| `trazabilidad/` | Dispositivos, lotes y trazabilidad | Lotes, dispositivos, evaluaciones, transferencias, historial, cierre, indicadores y auditoría |
| `evidencias/` | Archivos y evidencias | Validar, guardar en S3, ver con enlace firmado y eliminar (`/interno/evidencias` para trazabilidad) |
| `red/` | Centros y destinos | Centros, rutas, escenarios y flujo máximo (usa `math/flujo.py`) |
| `comun/` | Librería compartida | Conexión a la base, sesión y roles, llamadas entre servicios, errores y logs, migraciones |
| `local.py` | — | Los 4 servicios en un proceso, para desarrollo y pruebas |

Cada servicio tiene su `Dockerfile` (se construye desde la raíz del repositorio), su imagen en ECR y su servicio en ECS. Se actualiza sin tocar a los demás.

## Configuración por variables de entorno

| Variable | Quién la usa | Valor en AWS |
|---|---|---|
| `ECORAEE_DB_HOST`, `ECORAEE_DB_CA` | Todos | Endpoint de RDS; CA incluida en la imagen |
| `ECORAEE_DB_POOL` | Todos | Conexiones máximas del pool por tarea (4 por defecto, RNF-01) |
| `ECORAEE_DSN` | Local y docker-compose | `postgresql://…` |
| `ECORAEE_AUTH_URL` | trazabilidad, evidencias, red | `http://auth.ecoraee.local:8000` (Cloud Map) |
| `ECORAEE_EVIDENCIAS_URL` | trazabilidad | `http://evidencias.ecoraee.local:8000` |
| `ECORAEE_TOKEN_INTERNO` | Todos | Secrets Manager, inyectado por ECS |
| `ECORAEE_EVIDENCE_BUCKET` | evidencias | Bucket de evidencias |
| `ECORAEE_VERSION` | Todos | Etiqueta de la imagen (se ve en `/salud` y en Swagger) |

Sin `ECORAEE_AUTH_URL` ni `ECORAEE_EVIDENCIAS_URL`, las llamadas entre servicios se resuelven dentro del mismo proceso (`local.py`).

## Ejecutar

```bash
# Un proceso, PostgreSQL embebido (lo más rápido para programar)
python run_local.py                      # http://127.0.0.1:8000

# Contenedores separados, como en ECS, con un nginx que enruta igual que el ALB
docker compose up --build                # http://localhost:8080
docker compose stop evidencias           # simula la caída de un servicio
docker compose down -v                   # borra todo
```

Clave de todos los usuarios demo en local: `ecoraee2026`.

## Pruebas

```bash
cd backend && python -m unittest -v test_api
```

Son 7 pruebas: acceso, ciclo completo, evidencias, rollback, flujo máximo, integridad y servicio caído. `test_7_servicio_caido` apunta `evidencias` a un puerto cerrado y comprueba dos cosas:
- la llegada responde **503** y no cambia nada;
- cuando el servicio vuelve, la operación se completa.
