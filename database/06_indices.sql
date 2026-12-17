-- EcoRAEE Cloud · Prueba de rendimiento con índices (EXPLAIN ANALYZE antes y después).
-- Usa una tabla temporal con 200 000 movimientos sintéticos; no modifica las tablas reales.
--   psql -f 06_indices.sql
SET search_path = ecoraee;

CREATE TEMP TABLE historial_grande AS
SELECT g AS id,
       (g % 20000) + 1 AS dispositivo_id,
       (ARRAY['registrado','recolectado','evaluado','en_reciclaje','valorizado','cerrado'])[1 + g % 6] AS hacia,
       now() - (g || ' minutes')::interval AS fecha
FROM generate_series(1, 200000) AS g;
ANALYZE historial_grande;

-- 1) Sin índice: PostgreSQL recorre toda la tabla (Seq Scan).
EXPLAIN ANALYZE
SELECT * FROM historial_grande WHERE dispositivo_id = 1234 ORDER BY fecha;

-- 2) Índice compuesto igual al de la tabla real historial(dispositivo_id, fecha).
CREATE INDEX historial_grande_ix ON historial_grande(dispositivo_id, fecha);
ANALYZE historial_grande;

-- 3) Con índice: Index Scan, sin ordenar en memoria. Comparar "Execution Time" con el paso 1.
EXPLAIN ANALYZE
SELECT * FROM historial_grande WHERE dispositivo_id = 1234 ORDER BY fecha;

-- 4) Índice parcial: solo las filas que la consulta necesita (equipos ya cerrados).
EXPLAIN ANALYZE SELECT count(*) FROM historial_grande WHERE hacia = 'cerrado';
CREATE INDEX historial_grande_cerrado_ix ON historial_grande(dispositivo_id) WHERE hacia = 'cerrado';
ANALYZE historial_grande;
EXPLAIN ANALYZE SELECT count(*) FROM historial_grande WHERE hacia = 'cerrado';

-- Índices que ya existen en el esquema y la consulta que acelera cada uno:
--   dispositivo_lote_ix        GET /api/lotes (equipos por lote)
--   dispositivo_centro_ix      v_inventario (equipos por centro)
--   historial_dispositivo_ix   línea de tiempo del detalle del equipo
--   evidencia_dispositivo_ix   galería de evidencias del equipo
--   transferencia_abierta_uk   índice único parcial: un solo traslado abierto por equipo
SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = 'ecoraee' ORDER BY tablename, indexname;
