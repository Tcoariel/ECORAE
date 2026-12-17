-- EcoRAEE Cloud · Vistas para la aplicación y los indicadores (RF-BD-04, RF-INT-05).
SET search_path = ecoraee;

-- Inventario actual por centro.
CREATE VIEW v_inventario AS
SELECT c.id, c.nombre, c.tipo, c.capacidad_kg,
       count(d.id) AS dispositivos,
       coalesce(sum(d.peso_kg), 0) AS peso_kg,
       round(100 * coalesce(sum(d.peso_kg), 0) / c.capacidad_kg, 1) AS ocupacion
FROM centro c
LEFT JOIN dispositivo d ON d.centro_id = c.id AND d.estado <> 'cerrado'
GROUP BY c.id;

-- Línea de tiempo de cada dispositivo.
CREATE VIEW v_trazabilidad AS
SELECT h.dispositivo_id, h.fecha, h.desde, h.hacia,
       c.nombre AS centro, u.nombre AS usuario
FROM historial h
LEFT JOIN centro c ON c.id = h.centro_id
LEFT JOIN usuario u ON u.id = h.usuario_id;

-- Indicadores generales.
CREATE VIEW v_indicadores AS
SELECT count(*) AS dispositivos,
       coalesce(sum(peso_kg), 0) AS peso_kg,
       count(*) FILTER (WHERE estado = 'cerrado') AS cerrados,
       round(100.0 * count(*) FILTER (WHERE estado = 'cerrado') / nullif(count(*), 0), 1) AS trazabilidad_completa,
       count(*) FILTER (WHERE clasificacion IN ('reutilizable', 'reparable')) AS recuperables,
       count(*) FILTER (WHERE clasificacion = 'reciclable') AS reciclables,
       count(*) FILTER (WHERE clasificacion = 'no_recuperable') AS no_recuperables
FROM dispositivo;

-- Uso de cada ruta en el mes actual.
CREATE VIEW v_rutas AS
SELECT a.id, o.nombre AS origen, d.nombre AS destino, a.capacidad_kg,
       a.capacidad_kg - capacidad_disponible(a.id) AS usado_kg
FROM arista a
JOIN centro o ON o.id = a.origen_id
JOIN centro d ON d.id = a.destino_id;

-- Red de cada escenario para el módulo de flujo máximo (RF-INT-04).
CREATE VIEW v_red AS
SELECT e.id AS escenario_id, a.id AS arista_id, a.origen_id, a.destino_id,
       coalesce(ec.capacidad_kg, a.capacidad_kg) AS capacidad_kg
FROM escenario e
CROSS JOIN arista a
LEFT JOIN escenario_capacidad ec ON ec.escenario_id = e.id AND ec.arista_id = a.id;
