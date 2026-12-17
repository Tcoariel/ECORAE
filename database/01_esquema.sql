-- EcoRAEE Cloud · Esquema relacional (PostgreSQL 16 / Amazon RDS)
-- Orden de ejecución: 01_esquema, 02_reglas, 03_vistas, 04_datos.
CREATE SCHEMA IF NOT EXISTS ecoraee;
SET search_path = ecoraee;

-- Catálogo de roles de la matriz de acceso.
CREATE TABLE rol (
    codigo TEXT PRIMARY KEY,
    nombre TEXT NOT NULL
);

-- Centros: nodos de la red (acopio, reacondicionamiento, reciclaje, disposición, beneficiario).
CREATE TABLE centro (
    id           SERIAL PRIMARY KEY,
    nombre       TEXT NOT NULL UNIQUE,
    tipo         TEXT NOT NULL CHECK (tipo IN ('acopio', 'reacondicionamiento', 'reciclaje', 'disposicion', 'beneficiario')),
    municipio    TEXT NOT NULL,
    capacidad_kg NUMERIC(10,2) NOT NULL CHECK (capacidad_kg > 0)
);

-- Usuarios con un rol. Los operadores, gestores y beneficiarios pertenecen a un centro.
CREATE TABLE usuario (
    id         SERIAL PRIMARY KEY,
    usuario    TEXT NOT NULL UNIQUE CHECK (usuario ~ '^[a-z0-9._-]{3,40}$'),
    nombre     TEXT NOT NULL,
    clave_hash TEXT NOT NULL,
    rol        TEXT NOT NULL REFERENCES rol(codigo),
    centro_id  INTEGER REFERENCES centro(id),
    activo     BOOLEAN NOT NULL DEFAULT TRUE,
    CHECK (rol NOT IN ('operador', 'gestor', 'beneficiario') OR centro_id IS NOT NULL)
);

-- Sesiones de la API (se guarda solo el hash del token).
CREATE TABLE sesion (
    token_hash TEXT PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
    expira     TIMESTAMPTZ NOT NULL
);

-- Aristas dirigidas de la red con capacidad mensual en kg.
CREATE TABLE arista (
    id           SERIAL PRIMARY KEY,
    origen_id    INTEGER NOT NULL REFERENCES centro(id),
    destino_id   INTEGER NOT NULL REFERENCES centro(id),
    capacidad_kg NUMERIC(10,2) NOT NULL CHECK (capacidad_kg > 0),
    UNIQUE (origen_id, destino_id),
    CHECK (origen_id <> destino_id)
);

-- Estados del ciclo de vida y transiciones permitidas (relación T ⊆ E × E).
CREATE TABLE estado (
    codigo TEXT PRIMARY KEY,
    nombre TEXT NOT NULL,
    orden  SMALLINT NOT NULL UNIQUE
);

CREATE TABLE transicion (
    desde TEXT REFERENCES estado(codigo),
    hacia TEXT REFERENCES estado(codigo),
    PRIMARY KEY (desde, hacia)
);

CREATE TABLE lote (
    id             SERIAL PRIMARY KEY,
    codigo         TEXT NOT NULL UNIQUE,
    generador      TEXT NOT NULL,
    registrado_por INTEGER NOT NULL REFERENCES usuario(id),
    fecha          DATE NOT NULL DEFAULT current_date
);

CREATE TABLE dispositivo (
    id            SERIAL PRIMARY KEY,
    codigo        TEXT NOT NULL UNIQUE,
    lote_id       INTEGER NOT NULL REFERENCES lote(id) ON DELETE RESTRICT,
    categoria     TEXT NOT NULL CHECK (categoria IN ('computo', 'pantallas', 'telefonia', 'otros')),
    descripcion   TEXT NOT NULL DEFAULT '',
    peso_kg       NUMERIC(8,2) NOT NULL CHECK (peso_kg > 0),
    estado        TEXT NOT NULL DEFAULT 'registrado' REFERENCES estado(codigo),
    clasificacion TEXT CHECK (clasificacion IN ('reutilizable', 'reparable', 'reciclable', 'no_recuperable')),
    centro_id     INTEGER REFERENCES centro(id),
    fecha_cierre  DATE,
    CHECK (estado IN ('registrado', 'recolectado') OR clasificacion IS NOT NULL),
    CHECK ((estado = 'cerrado') = (fecha_cierre IS NOT NULL))
);
CREATE INDEX dispositivo_lote_ix ON dispositivo(lote_id);
CREATE INDEX dispositivo_centro_ix ON dispositivo(centro_id);

-- Historial de estados (RN-01). Lo llena un trigger.
CREATE TABLE historial (
    id             SERIAL PRIMARY KEY,
    dispositivo_id INTEGER NOT NULL REFERENCES dispositivo(id) ON DELETE CASCADE,
    desde          TEXT,
    hacia          TEXT NOT NULL,
    centro_id      INTEGER REFERENCES centro(id),
    usuario_id     INTEGER REFERENCES usuario(id),
    fecha          TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX historial_dispositivo_ix ON historial(dispositivo_id, fecha);

CREATE TABLE evaluacion (
    id             SERIAL PRIMARY KEY,
    dispositivo_id INTEGER NOT NULL REFERENCES dispositivo(id),
    tecnico_id     INTEGER NOT NULL REFERENCES usuario(id),
    condicion      TEXT NOT NULL CHECK (condicion IN ('funcional', 'falla_menor', 'falla_mayor', 'inservible')),
    clasificacion  TEXT NOT NULL CHECK (clasificacion IN ('reutilizable', 'reparable', 'reciclable', 'no_recuperable')),
    nota           TEXT NOT NULL DEFAULT '',
    fecha          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE transferencia (
    id             SERIAL PRIMARY KEY,
    dispositivo_id INTEGER NOT NULL REFERENCES dispositivo(id),
    arista_id      INTEGER NOT NULL REFERENCES arista(id),
    peso_kg        NUMERIC(8,2) NOT NULL CHECK (peso_kg > 0),
    estado         TEXT NOT NULL DEFAULT 'en_transito' CHECK (estado IN ('en_transito', 'recibida')),
    autorizada_por INTEGER NOT NULL REFERENCES usuario(id),
    recibida_por   INTEGER REFERENCES usuario(id),
    salida         TIMESTAMPTZ NOT NULL DEFAULT now(),
    llegada        TIMESTAMPTZ,
    CHECK (estado = 'en_transito' OR (recibida_por IS NOT NULL AND llegada IS NOT NULL))
);
CREATE UNIQUE INDEX transferencia_abierta_uk ON transferencia(dispositivo_id) WHERE estado = 'en_transito';

-- Metadatos de archivos; el archivo vive en S3 (nube) o en disco (local).
CREATE TABLE evidencia (
    id               UUID PRIMARY KEY,
    dispositivo_id   INTEGER NOT NULL REFERENCES dispositivo(id) ON DELETE CASCADE,
    transferencia_id INTEGER REFERENCES transferencia(id),
    proposito        TEXT NOT NULL CHECK (proposito IN ('registro', 'evaluacion', 'transferencia', 'cierre')),
    nombre           TEXT NOT NULL,
    tipo             TEXT NOT NULL CHECK (tipo IN ('image/png', 'image/jpeg', 'application/pdf')),
    tamano           INTEGER NOT NULL CHECK (tamano BETWEEN 1 AND 5242880),
    subida_por       INTEGER NOT NULL REFERENCES usuario(id),
    fecha            TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX evidencia_dispositivo_ix ON evidencia(dispositivo_id);

-- Escenarios para el modelo de flujo máximo.
CREATE TABLE escenario (
    id          SERIAL PRIMARY KEY,
    nombre      TEXT NOT NULL UNIQUE,
    descripcion TEXT NOT NULL DEFAULT ''
);

CREATE TABLE escenario_capacidad (
    escenario_id INTEGER REFERENCES escenario(id) ON DELETE CASCADE,
    arista_id    INTEGER REFERENCES arista(id),
    capacidad_kg NUMERIC(10,2) NOT NULL CHECK (capacidad_kg >= 0),
    PRIMARY KEY (escenario_id, arista_id)
);

CREATE TABLE resultado_flujo (
    id           SERIAL PRIMARY KEY,
    escenario_id INTEGER NOT NULL REFERENCES escenario(id) ON DELETE CASCADE,
    flujo_maximo NUMERIC(12,2) NOT NULL,
    detalle      JSONB NOT NULL,
    fecha        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Auditoría de cambios importantes.
CREATE TABLE auditoria (
    id         SERIAL PRIMARY KEY,
    tabla      TEXT NOT NULL,
    registro   TEXT NOT NULL,
    accion     TEXT NOT NULL,
    usuario_id INTEGER,
    fecha      TIMESTAMPTZ NOT NULL DEFAULT now(),
    datos      JSONB
);
