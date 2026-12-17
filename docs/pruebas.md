# Plan de pruebas

Casos CP-01 a CP-15 del documento del Proyecto Integrador. Las pruebas automáticas se ejecutan así:

```bash
python math/test_flujo.py                       # CP-07, CP-08
cd backend && python -m unittest test_api       # CP-01 a CP-05, CP-09, CP-13, CP-16
python infrastructure/smoke.py <url> --clave …  # CP-10
```

Estados: **Aprobado** (ejecutado y correcto), **Pendiente AWS** (se ejecuta con el entorno desplegado y se guarda la captura en `evidence/`).

| ID | Prueba | Precondición y datos | Pasos | Resultado esperado | Cómo se verifica | Estado |
|---|---|---|---|---|---|---|
| CP-01 | Acceso por rol | Usuarios demo | Login con clave mala; pedir `/resumen` sin token; el generador intenta evaluar | 401, 401 y 403 | `test_1_acceso` | Aprobado |
| CP-02 | Registro y lote | LOTE-T1 con T-001 | Registrar el lote; repetir el mismo código | 201 y luego 409 por duplicado | `test_2_ciclo_completo` | Aprobado |
| CP-03 | Transición de estado | EQ-002 registrado | Intentar cerrarlo directo por la API y por SQL | API: 400 «El equipo aún no llega a un destino final»; SQL: trigger «Transición no permitida» | `test_4_…`, `07_transacciones.sql` T2 | Aprobado |
| CP-04 | Integridad referencial | LOTE-001 con equipos | Borrar el lote; crear una ruta a un centro inexistente | ForeignKeyViolation en ambos casos | `test_6_integridad_referencial` | Aprobado |
| CP-05 | Transacción | Llegada que la base rechaza | La escuela intenta recibir un envío al taller | Se deshacen la fila y el archivo: no queda evidencia huérfana | `test_2_…` (cuenta archivos), `07_transacciones.sql` T1 y T5 | Aprobado |
| CP-06 | Optimización SQL | 200 000 filas sintéticas | EXPLAIN ANALYZE sin índice y con índice | Seq Scan ≈ 22 ms → Index Scan ≈ 0,1 ms (`evidence/CP-06_indices.txt`) | `database/06_indices.sql` | Aprobado |
| CP-07 | Flujo máximo | Red de 6 nodos de Cormen | Ejecutar Edmonds-Karp | 23, igual al cálculo manual | `math/test_flujo.py` | Aprobado |
| CP-08 | Corte mínimo | Escenario base | Calcular el corte | 5 aristas, suma 1 250 = flujo máximo | `math/test_flujo.py`, `math/README.md` §4 | Aprobado |
| CP-09 | Integración matemática | Red leída de la base | `POST /api/escenarios/{id}/flujo` | Resultado válido, guardado en `resultado_flujo` | `test_5_flujo_maximo_y_resumen` | Aprobado (local) · Pendiente AWS |
| CP-10 | Conectividad cloud | Stack desplegado | `smoke.py` contra CloudFront | Frontend 200, login, evidencia firmada; la URL sin firma da 403 | `infrastructure/smoke.py` | Aprobado (local) · Pendiente AWS |
| CP-11 | IAM | ECS Exec en las tareas `trazabilidad` y `evidencias` | `put_object` a `evidencias/` desde cada una | `trazabilidad` da AccessDenied; `evidencias` funciona | Manual (`infrastructure/README.md`) | Pendiente AWS |
| CP-12 | IaC | Cuenta sin el stack | `deploy.py` desde cero y luego otra vez | Crea todo sin pasos manuales; la segunda vez actualiza sin error | `infrastructure/deploy.py`, `cfn-lint` sin errores | Pendiente AWS |
| CP-13 | Trazabilidad | T-001 | Recorrer el ciclo completo hasta el cierre | Historial ordenado: registrado → … → cerrado; evidencia visible | `test_2_ciclo_completo` | Aprobado |
| CP-14 | Monitorización | Stack desplegado | Bajar `evidencias` a 0 tareas y confirmar una llegada | 503 en la app, error de comunicación en el log de `trazabilidad`, `AlarmUnhealthyEvidencias` en ALARM, correo SNS | Manual (`infrastructure/README.md`) | Pendiente AWS |
| CP-16 | Microservicios e integración | docker-compose con las 4 imágenes; en AWS, ECS | Ciclo completo por el gateway; prueba de que el rechazo deja sin evidencia; detener `evidencias` y reintentar | Historial completo; 400 sin evidencia huérfana; 503 «El servicio de evidencias no responde» y luego 200 | `evidence/PIII_microservicios_compose.txt`, `test_7_servicio_caido` | Aprobado (local) · Pendiente AWS |
| CP-17 | Respaldo y restauración | Base con datos demo | `pg_dump`, borrar la base, `pg_restore` | Mismos conteos en 7 tablas, 7 triggers y la regla RN-09 presentes | `evidence/CP-17_respaldo_restauracion.txt` | Aprobado |
| CP-18 | Borrado seguro (RN-09) | Equipo reparable recolectado | Evaluar sin declarar los datos; declarar «se destruye en la planta»; insertar lo mismo por SQL | 422, 400 y CheckViolation | `test_2_ciclo_completo` | Aprobado |
| RNF-01 | Rendimiento | Entorno AWS, 100 peticiones por operación, 5 usuarios simultáneos | `infrastructure/carga.py` antes y después del pool de conexiones | p95: lecturas < 1 s, flujo < 2 s, login < 3 s | `evidence/RNF-01_rendimiento.txt` | Aprobado (lecturas 154–180 ms, login 2,9 s) |
| CP-15 | Usabilidad e inclusión | Recorridos simulados de operador, técnico, coordinador y taller | Recibir lote, evaluar con foto, enviar, confirmar llegada, en escritorio y móvil | Se identifican y corrigen barreras | Ver tabla de abajo | Revisión heurística aprobada · Falta probar con 3 personas reales |

## CP-15 · Barreras encontradas y corregidas

Revisión con capturas en Chrome a 1366 × 820 y 390 × 844, más la guía Web Interface Guidelines.

| Barrera | Corrección |
|---|---|
| En móvil la página se desbordaba a lo ancho | La grilla usa `minmax(0, 1fr)`; el menú se desplaza en horizontal |
| La ruta del equipo encimaba «Reacondicionamiento» y «Asignado» | Corte de palabras con guion y desplazamiento propio |
| El coordinador veía primero «Acopio Sur» para un equipo reparable | Los destinos se ordenan según la clasificación y el primero dice «recomendado» |
| El botón Atrás del navegador salía de la app | Cada sección tiene su URL (`#equipos`, `#red`…) |
| Sin atajo para lectores de pantalla | Enlace «Saltar al contenido», foco visible dorado, `aria-live` en avisos |
| Borrar una evidencia era inmediato | Diálogo de confirmación con «Conservar» enfocado por defecto |

## Defectos registrados y vueltos a probar

| Defecto | Severidad | Corrección | Prueba |
|---|---|---|---|
| La política IAM daba permiso a `lotes/*`, pero la app guarda en `evidencias/*`: toda subida en AWS daba AccessDenied | Alta | La política de S3 (hoy en `RoleEvidencias`) y la regla de ciclo de vida usan `evidencias/` | CP-10 y CP-11 en AWS |
| Si la base rechazaba una llegada, el archivo subido quedaba huérfano en S3 o en el disco | Media | `con_archivo_temporal()` borra el archivo cuando la operación falla | CP-05 (`test_2_…` cuenta los archivos) |
| Un gestor podía cerrar equipos de otro centro; se podían subir o borrar evidencias de equipos cerrados; un técnico podía reclasificar un equipo en camino; el generador veía traslados ajenos | Alta | Validación de centro, de estado cerrado y de traslado abierto; filtro por generador en `/api/transferencias` | `test_2_…` (403 y 400 nuevos) |
| Porcentajes con punto decimal («0.8%») | Baja | `Intl` con `es-EC` («0,8 %») | Visual |
