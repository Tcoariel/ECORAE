PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS actores (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 nombre TEXT NOT NULL CHECK(length(trim(nombre)) BETWEEN 1 AND 120),
 tipo TEXT NOT NULL CHECK(tipo IN ('Generador','Acopio','Transportista','Gestor')),
 municipio TEXT NOT NULL CHECK(length(trim(municipio)) BETWEEN 1 AND 120)
);
CREATE TABLE IF NOT EXISTS lotes (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 codigo TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK(length(trim(codigo)) BETWEEN 1 AND 120),
 categoria TEXT NOT NULL CHECK(categoria IN ('Computo','Pantallas','Telefonia','Otros')),
 peso_kg REAL NOT NULL CHECK(peso_kg > 0 AND peso_kg <= 1000000),
 actor_id INTEGER NOT NULL REFERENCES actores(id) ON DELETE RESTRICT,
 fecha TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS movimientos (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 lote_id INTEGER NOT NULL REFERENCES lotes(id) ON DELETE RESTRICT,
 actor_id INTEGER NOT NULL REFERENCES actores(id) ON DELETE RESTRICT,
 etapa TEXT NOT NULL CHECK(etapa IN ('Recoleccion','Transporte','Acopio','Valorizacion','Disposicion final')),
 fecha TEXT NOT NULL,
 nota TEXT NOT NULL DEFAULT '' CHECK(length(nota) <= 500)
);
CREATE INDEX IF NOT EXISTS idx_lotes_actor ON lotes(actor_id);
CREATE INDEX IF NOT EXISTS idx_mov_lote_fecha ON movimientos(lote_id, fecha, id);
CREATE INDEX IF NOT EXISTS idx_mov_actor ON movimientos(actor_id);
