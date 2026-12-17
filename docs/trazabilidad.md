# Matriz de trazabilidad

Objetivo → requisito → componente → prueba → evidencia.

| Objetivo | Requisito | Componente | Prueba | Evidencia |
|---|---|---|---|---|
| Formalizar reglas | RF-MD-01 | `math/README.md` §1 (6 reglas con tablas de verdad, R6 = RN-09) | Revisión docente | Documento |
| | RF-MD-02 | `math/README.md` §2, tablas `estado` y `transicion` | CP-03 | `test_4_…` |
| Red logística | RF-MD-03 | `math/flujo.py` `red_ecoraee()`, vista `v_red` | CP-09 | `test_5_…` |
| | RF-MD-04 | `math/flujo.py` `flujo_maximo()` | CP-07, CP-08 | `math/test_flujo.py` |
| | RF-MD-05 | 3 escenarios en `04_datos.sql`, vista Red y capacidad | CP-08 | `math/README.md` §4 |
| Nube segura | RF-CL-01 | Bucket `Frontend` + CloudFront OAC (`edge.json`) | CP-10 | `smoke.py`, captura |
| | RF-CL-02 | 4 microservicios en ECS Fargate (`servicios.json`), imágenes en ECR, ALB interno + VPC Origin | CP-10, CP-16 | `smoke.py`, `evidence/PIII_microservicios_compose.txt`, captura de ECS |
| | RF-CL-03 | VPC, 4 subredes, SG `AppSg` y `DbSg` | CP-10, CP-11 | Captura de la consola |
| | RF-CL-04 | `ExecutionRole`, un rol por servicio (`Role*`), `RoleMigraciones` temporal, grupos | CP-11 | Captura de AccessDenied |
| | RF-CL-05 | `infra.json`, `edge.json`, `deploy.py` | CP-12 | Log del despliegue |
| | RF-CL-06 | Logs por servicio, Container Insights, `Errores*`, 12 alarmas, SNS | CP-14 | Captura de la alarma |
| | RF-CL-07 | Dockerfiles, ECR, ECS Fargate, autoescalado por CPU, circuit breaker (`servicios.json`) | CP-16 | `test_7_servicio_caido`, captura de ECS |
| | RNF-01 | Pool de conexiones (`comun/db.py`), `auth` con 0,5 vCPU, `infrastructure/carga.py` | RNF-01 | `evidence/RNF-01_rendimiento.txt` |
| | RNF-08 | `Budget`, etiquetas, tabla de costos | — | Captura de Budgets |
| Base de datos | RF-BD-01 | `database/README.md` (ER, EER, modelo lógico y físico), `01_esquema.sql` | — | Diagrama |
| | RF-BD-02 | CHECK, FK, UNIQUE, valores por defecto | CP-02, CP-04 | `test_2_…`, `test_6_…` |
| | RF-BD-03 | `database/README.md` normalización | Revisión docente | Documento |
| | RF-BD-04 | `03_vistas.sql`, `05_consultas.sql` | — | Salida de psql |
| | RF-BD-05 | Triggers y funciones de `02_reglas.sql` | CP-03, CP-05 | `test_4_…` |
| | RF-BD-06 | `06_indices.sql` | CP-06 | EXPLAIN ANALYZE |
| | RF-BD-07 | `07_transacciones.sql`, `validar_capacidad()` con FOR UPDATE | CP-05 | Salida de psql |
| | Respaldo | RDS PITR, snapshot final, `pg_dump`/`pg_restore` | CP-17 | `evidence/CP-17_respaldo_restauracion.txt` |
| Innovación responsable | RF-IN-01 a RF-IN-05 | `innovation/README.md` | Revisión docente | Documento y pitch |
| Arquitectura empresarial | RF-AE-01 a RF-AE-06 | `docs/arquitectura-empresarial.md` | Revisión docente | Documento |
| Plataforma integrada | RF-INT-01 | Login, `sesion`, `exigir()` por rol | CP-01 | `test_1_acceso` |
| | RF-INT-02 | Endpoints de lotes, dispositivos, evaluaciones, transferencias, evidencias | CP-02, CP-13 | `test_2_…` |
| | RF-INT-03 | `historial`, `v_trazabilidad`, panel de detalle | CP-13 | `test_2_…`, captura |
| | RF-INT-04 | `POST /api/escenarios/{id}/flujo` | CP-09 | `test_5_…` |
| | RF-INT-05 | `v_indicadores`, `v_inventario`, vista Resumen | — | Captura |
| | RF-INT-06 | Este repositorio, `run_local.py` | CP-12 | README |
| Reglas de negocio | RN-01 | `registrar_historial()` | CP-13 | `test_2_…` |
| | RN-02 | `validar_estado()`, `aplicar_evaluacion()` | CP-01, CP-03 | `test_1_…`, `test_4_…` |
| | RN-03 | `recibir_transferencia()` | CP-13 | `test_2_…` (la escuela no recibe lo del taller) |
| | RN-04 | `DESTINOS` en `backend/trazabilidad/rutas.py` | CP-13 | `test_2_…` |
| | RN-05 | `validar_capacidad()` | CP-05 | `07_transacciones.sql` T4 |
| | RN-06 | `recibir_transferencia()` en una transacción | CP-05 | `test_4_…` |
| | RN-07 | Enlaces firmados de 120 s, solo el autor borra | CP-10 | `test_3_…`, `smoke.py` |
| | RN-08 | Cierre con archivo obligatorio, `fecha_cierre` | CP-13 | `test_2_…` |
| | RN-09 | `08_borrado_seguro.sql` (CHECK), campo `borrado_datos` en la API y en la interfaz; viene de `innovation/README.md` §3.1 | CP-18 | `test_2_…` |
