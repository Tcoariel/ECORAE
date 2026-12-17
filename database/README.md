# Sistemas de Gestión de Bases de Datos

PostgreSQL 16 (Amazon RDS en la nube, `pgserver` embebido en local). Esquema `ecoraee`.

| Script | Contenido | Requisito |
|---|---|---|
| `01_esquema.sql` | 17 tablas, PK/FK, CHECK, UNIQUE, valores por defecto, índices | RF-BD-01, RF-BD-02 |
| `02_reglas.sql` | Funciones y triggers de las reglas de negocio | RF-BD-05 |
| `03_vistas.sql` | Vistas para la app e indicadores | RF-BD-04 |
| `04_datos.sql` | Datos sintéticos: 6 centros, 8 rutas, 9 usuarios, 3 escenarios, 1 lote | DML |
| `05_consultas.sql` | 10 consultas: joins, subconsultas, agregaciones, CTE, ventanas, ROLLUP | RF-BD-04 |
| `06_indices.sql` | EXPLAIN ANALYZE antes y después de crear índices | RF-BD-06 |
| `07_transacciones.sql` | Atomicidad, ROLLBACK, SAVEPOINT, bloqueo FOR UPDATE | RF-BD-07 |
| `08_borrado_seguro.sql` | Migración idempotente: columna `evaluacion.borrado_datos` y regla RN-09 | RF-BD-02, RF-BD-05 |

La app ejecuta `01` a `04` al crear la base y `08` siempre, también sobre una base ya creada (`backend/comun/bootstrap.py`). Los scripts `05` a `07` se ejecutan a mano:

```bash
psql "$ECORAEE_DSN" -f database/05_consultas.sql
```

## Modelo entidad-relación

```mermaid
erDiagram
  ROL ||--o{ USUARIO : tiene
  CENTRO ||--o{ USUARIO : "trabaja en"
  USUARIO ||--o{ SESION : abre
  USUARIO ||--o{ LOTE : registra
  LOTE ||--|{ DISPOSITIVO : contiene
  ESTADO ||--o{ DISPOSITIVO : "estado actual"
  CENTRO ||--o{ DISPOSITIVO : "ubicación"
  ESTADO ||--o{ TRANSICION : desde
  DISPOSITIVO ||--o{ HISTORIAL : "deja huella"
  DISPOSITIVO ||--o{ EVALUACION : recibe
  USUARIO ||--o{ EVALUACION : "evalúa (técnico)"
  CENTRO ||--o{ ARISTA : origen
  CENTRO ||--o{ ARISTA : destino
  ARISTA ||--o{ TRANSFERENCIA : "usa"
  DISPOSITIVO ||--o{ TRANSFERENCIA : "se mueve"
  DISPOSITIVO ||--o{ EVIDENCIA : documenta
  TRANSFERENCIA ||--o{ EVIDENCIA : "prueba de llegada"
  ESCENARIO ||--o{ ESCENARIO_CAPACIDAD : ajusta
  ARISTA ||--o{ ESCENARIO_CAPACIDAD : "capacidad alterna"
  ESCENARIO ||--o{ RESULTADO_FLUJO : calcula
```

`auditoria` no tiene claves foráneas a propósito. Guarda una copia JSON del registro y debe sobrevivir aunque el registro original cambie.

## Diccionario resumido

| Tabla | Clave | Columnas importantes | Reglas |
|---|---|---|---|
| `centro` | id | nombre UNIQUE, tipo, capacidad_kg | tipo ∈ {acopio, reacondicionamiento, reciclaje, disposicion, beneficiario}; capacidad > 0 |
| `usuario` | id | usuario UNIQUE, rol FK, centro_id FK | operador, gestor y beneficiario deben tener centro |
| `arista` | id | origen_id, destino_id, capacidad_kg | UNIQUE(origen, destino); origen ≠ destino |
| `dispositivo` | id | codigo UNIQUE, lote_id, estado FK, clasificacion, centro_id | clasificado desde 'evaluado'; `fecha_cierre` solo si está cerrado |
| `historial` | id | dispositivo_id, desde, hacia, centro_id, usuario_id, fecha | lo llena el trigger `registrar_historial` (RN-01) |
| `transferencia` | id | dispositivo_id, arista_id, peso_kg, estado | un solo traslado abierto por equipo (índice único parcial) |
| `evidencia` | id UUID | proposito, tipo, tamano, subida_por | PNG, JPEG o PDF; máximo 5 MB; el archivo vive en S3 |

## Modelo EER: especializaciones

El modelo ER de arriba se extiende con tres jerarquías. En las tres se eligió **una sola tabla con discriminador** en lugar de una tabla por subtipo, porque los subtipos casi no tienen atributos propios y así las claves foráneas apuntan a una sola tabla.

| Superclase | Discriminador | Subclases | Restricción | Atributos o reglas propias del subtipo |
|---|---|---|---|---|
| `USUARIO` | `rol` | admin, generador, operador, tecnico, coordinador, gestor, beneficiario | Disjunta y total | operador, gestor y beneficiario deben tener `centro_id` (CHECK). Solo tecnico evalúa (trigger RN-02) |
| `CENTRO` | `tipo` | acopio, reacondicionamiento, reciclaje, disposicion, beneficiario | Disjunta y total | El tipo decide los destinos válidos (RN-04) |
| `EVIDENCIA` | `proposito` | registro, evaluacion, transferencia, cierre | Disjunta y total | `transferencia` exige `transferencia_id` (RN-03) y `cierre` es obligatorio para cerrar (RN-08) |

```mermaid
flowchart TB
  U[USUARIO] -->|d, total: rol| U1[técnico] & U2[operador] & U3[coordinador] & U4[gestor / beneficiario] & U5[generador / admin]
  C[CENTRO] -->|d, total: tipo| C1[acopio] & C2[reacondicionamiento] & C3[reciclaje] & C4[disposición] & C5[beneficiario]
  V[EVIDENCIA] -->|d, total: propósito| V1[registro] & V2[evaluación] & V3[llegada] & V4[cierre]
```

`EVALUACION` es una entidad débil en la práctica: no tiene sentido sin su `DISPOSITIVO`. `TRANSICION` es una relación recursiva de `ESTADO` consigo mismo (el autómata de RF-MD-02).

## Modelo lógico (relacional)

Notación: **subrayado = PK** (aquí en negrita), *cursiva = FK*.

- rol(**codigo**, nombre)
- centro(**id**, nombre ᵁ, tipo, municipio, capacidad_kg)
- usuario(**id**, usuario ᵁ, nombre, clave_hash, *rol*, *centro_id*, activo)
- sesion(**token_hash**, *usuario_id*, expira)
- arista(**id**, *origen_id*, *destino_id*, capacidad_kg) · UNIQUE(origen_id, destino_id)
- estado(**codigo**, nombre, orden ᵁ)
- transicion(***desde***, ***hacia***)
- lote(**id**, codigo ᵁ, generador, *registrado_por*, fecha)
- dispositivo(**id**, codigo ᵁ, *lote_id*, categoria, descripcion, peso_kg, *estado*, clasificacion, *centro_id*, fecha_cierre)
- historial(**id**, *dispositivo_id*, desde, hacia, *centro_id*, *usuario_id*, fecha)
- evaluacion(**id**, *dispositivo_id*, *tecnico_id*, condicion, clasificacion, borrado_datos, nota, fecha)
- transferencia(**id**, *dispositivo_id*, *arista_id*, peso_kg, estado, *autorizada_por*, *recibida_por*, salida, llegada)
- evidencia(**id**, *dispositivo_id*, *transferencia_id*, proposito, nombre, tipo, tamano, *subida_por*, fecha)
- escenario(**id**, nombre ᵁ, descripcion)
- escenario_capacidad(***escenario_id***, ***arista_id***, capacidad_kg)
- resultado_flujo(**id**, *escenario_id*, flujo_maximo, detalle, fecha)
- auditoria(**id**, tabla, registro, accion, usuario_id, fecha, datos) · sin FK a propósito

## Modelo físico (PostgreSQL 16)

| Decisión | Dónde | Por qué |
|---|---|---|
| `SERIAL` como clave sustituta; `UUID` en `evidencia` | `01_esquema.sql` | El UUID es también el nombre del objeto en S3 y no se puede adivinar |
| `NUMERIC(10,2)` para kilos | `centro`, `arista`, `transferencia` | Sin errores de redondeo al sumar capacidades |
| `TIMESTAMPTZ` con `clock_timestamp()` en `historial` | `01_esquema.sql` | Orden exacto aunque haya varios cambios en una transacción |
| `JSONB` en `auditoria` y `resultado_flujo` | `01_esquema.sql` | Guarda la foto completa del registro o del corte mínimo sin columnas fijas |
| Índice único parcial: un traslado `en_transito` por equipo | `01_esquema.sql` | Regla de negocio impuesta por la base |
| Índices B-tree en FK (`dispositivo.lote_id`, `dispositivo.centro_id`, `evidencia.dispositivo_id`) y compuesto `historial(dispositivo_id, fecha)` | `01_esquema.sql`, medido en `06_indices.sql` | Seq Scan ≈ 22 ms → Index Scan ≈ 0,1 ms (CP-06) |
| Esquema propio `ecoraee`; rol `ecoraee_app` solo con DML | `bootstrap.py` | Mínimo privilegio: la app no puede cambiar el esquema |
| RDS db.t4g.micro, gp3 20 GB cifrado, TLS `verify-full`, autenticación IAM | `infrastructure/infra.json` | Sin contraseñas en la app; datos cifrados en reposo y en tránsito |

## Dependencias funcionales (RF-BD-03)

| Tabla | Dependencias funcionales | Forma normal |
|---|---|---|
| centro | id → nombre, tipo, municipio, capacidad_kg · nombre → id | FNBC (ambos determinantes son claves) |
| usuario | id → usuario, nombre, clave_hash, rol, centro_id, activo · usuario → id | FNBC |
| arista | id → origen_id, destino_id, capacidad_kg · (origen_id, destino_id) → id | FNBC |
| lote | id → codigo, generador, registrado_por, fecha · codigo → id | FNBC |
| dispositivo | id → codigo, lote_id, categoria, descripcion, peso_kg, estado, clasificacion, centro_id, fecha_cierre · codigo → id | 3FN (ver excepción de `estado` y `centro_id`) |
| evaluacion | id → dispositivo_id, tecnico_id, condicion, clasificacion, borrado_datos, nota, fecha | FNBC |
| transferencia | id → dispositivo_id, arista_id, peso_kg, estado, autorizada_por, recibida_por, salida, llegada | 3FN (ver excepción de `peso_kg`) |
| escenario_capacidad | (escenario_id, arista_id) → capacidad_kg | FNBC |
| transicion | sin atributos no clave | FNBC |

No existe, por ejemplo, `centro_id → municipio` dentro de `dispositivo`: el municipio solo vive en `centro`. Eso elimina la dependencia transitiva `dispositivo.id → centro_id → municipio`.

## Reglas en la base (RF-BD-05)

| Objeto | Tipo | Regla |
|---|---|---|
| `validar_estado()` | trigger BEFORE UPDATE | RN-02: solo transiciones de la tabla `transicion` |
| `registrar_historial()` | trigger AFTER INSERT/UPDATE | RN-01: cada cambio de estado queda en el historial |
| `aplicar_evaluacion()` | trigger BEFORE INSERT | RN-02: solo el rol técnico; actualiza la clasificación |
| `evaluacion_rn09_borrado` | CHECK | RN-09: un equipo reutilizable o reparable no sale sin borrar los datos del donante |
| `validar_capacidad()` | trigger BEFORE INSERT + `FOR UPDATE` | RN-05: capacidad mensual de la ruta, a prueba de concurrencia |
| `recibir_transferencia()` | función | RN-03 y RN-06: valida el receptor y la evidencia; mueve el equipo en una transacción |
| `auditar()` | trigger | Copia JSON de los cambios en dispositivos, evaluaciones y transferencias |

## Normalización (RF-BD-03)

- **1FN**: todos los atributos son atómicos. Los equipos de un lote están en filas de `dispositivo`, no en una lista dentro de `lote`.
- **2FN**: todas las tablas tienen clave simple, salvo `transicion` y `escenario_capacidad`. En esas dos, todos los atributos dependen de la clave completa.
- **3FN**: no hay dependencias transitivas:
  - el nombre del centro no se repite en `dispositivo`, solo `centro_id`
  - el nombre del estado vive en `estado`
  - la capacidad de una ruta vive en `arista`

**Excepciones justificadas**

- `transferencia.peso_kg` copia el peso del equipo. Si el equipo se corrige después, el consumo histórico de la ruta no debe cambiar.
- `dispositivo.estado` y `dispositivo.centro_id` repiten el último registro de `historial`. Así la consulta más frecuente (inventario actual) no tiene que buscar el último movimiento. El trigger mantiene ambos sincronizados.
- `lote.generador` es texto libre en vez de tabla. El generador puede ser cualquier organización y no inicia sesión. Si en el futuro lo necesita, pasaría a ser un usuario.

## Respaldo y recuperación

- RDS guarda **backups automáticos** con restauración a cualquier punto en el tiempo. Son 7 días por defecto (`BackupDias` en `infrastructure/infra.json`); las cuentas con plan gratuito solo aceptan 1 (`deploy.py --backup-dias 1`).
- Al borrar el stack se crea un **snapshot final** (`DeletionPolicy: Snapshot`).
- Para un respaldo lógico: `pg_dump --schema=ecoraee -Fc > ecoraee.dump`. Para restaurar: `pg_restore -d ecoraee ecoraee.dump`.
- **Prueba real (CP-17):** se respaldó la base, se borró, se restauró y se compararon los conteos de 7 tablas, los 7 triggers y la regla RN-09. Todo coincide: `evidence/CP-17_respaldo_restauracion.txt`.
- **RPO / RTO:** en RDS se pierden como máximo 5 minutos de datos (restauración a un punto en el tiempo). La restauración lógica local tardó 30 s.
