# Evidencias

Capturas, logs y resultados organizados por entrega. Cada archivo se nombra `CP-XX_descripcion.png` (o `.txt`), para que la matriz de `docs/trazabilidad.md` lo encuentre.

## Generadas en local (ya reproducibles)

| Prueba | Cómo generar la evidencia |
|---|---|
| CP-01 a CP-05, CP-13 | `cd backend && python -m unittest -v test_api > ../evidence/CP-01_05_13_api.txt 2>&1` |
| CP-06 | `psql "$ECORAEE_DSN" -f database/06_indices.sql > evidence/CP-06_indices.txt` |
| CP-07, CP-08 | `python math/test_flujo.py -v > evidence/CP-07_08_flujo.txt 2>&1` |
| CP-15 | Capturas de la app en escritorio y móvil (Chrome, modo dispositivo) |
| CP-16 | `docker compose up -d` y `python infrastructure/demo_ciclo.py http://localhost:8080 --clave ecoraee2026 --compose` → `evidence/PIII_microservicios_compose.txt` (microservicios, saga y servicio caído) |

## Pendientes en AWS (capturar después de `deploy.py`)

| Prueba | Qué capturar |
|---|---|
| CP-10 | Salida de `infrastructure/smoke.py` contra la URL de CloudFront |
| CP-11 | ECS Exec: `put_object` desde `trazabilidad` → AccessDenied; desde `evidencias` → OK |
| CP-16 | Consola de ECS: 4 servicios con 1 tarea en RUNNING; ECR con 4 repositorios; Cloud Map `ecoraee.local` |
| CP-12 | Consola de CloudFormation con los tres stacks (`core`, `servicios`, `edge`) en `CREATE_COMPLETE`, y la segunda ejecución de `deploy.py` |
| CP-14 | Con `evidencias` en 0 tareas: el error de comunicación en el log de `trazabilidad`, `AlarmUnhealthyEvidencias` en ALARM, Container Insights y el correo de SNS |
| RNF-08 | AWS Budgets con el presupuesto mensual y Cost Explorer filtrado por `Project=EcoRAEE` |
| RF-CL-03 | Consola de VPC: subredes, tablas de rutas y grupos de seguridad |
| RNF-01 | Ya guardado: `RNF-01_rendimiento.txt` (percentiles antes y después del pool de conexiones) |
| CP-17 | Ya guardado: `CP-17_respaldo_restauracion.txt` (pg_dump, borrado y pg_restore con conteos iguales) |
| CP-18 | Captura del formulario de evaluación con «Datos del donante» y el error de RN-09 |
