-- EcoRAEE Cloud · Consultas de análisis (evidencia para el curso de Base de Datos).
-- Ejecutar después de 01..04:  psql -f 05_consultas.sql
SET search_path = ecoraee;

-- C1. JOIN de cuatro tablas: dispositivos con su lote, centro actual y nombre de estado.
SELECT d.codigo, l.codigo AS lote, c.nombre AS centro, e.nombre AS estado, d.peso_kg
FROM dispositivo d
JOIN lote l        ON l.id = d.lote_id
JOIN estado e      ON e.codigo = d.estado
LEFT JOIN centro c ON c.id = d.centro_id
ORDER BY e.orden, d.codigo;

-- C2. Agregación con GROUP BY y HAVING: categorías que superan 2 kg en la red.
SELECT categoria, count(*) AS equipos, sum(peso_kg) AS peso_total, round(avg(peso_kg), 2) AS peso_promedio
FROM dispositivo
GROUP BY categoria
HAVING sum(peso_kg) > 2
ORDER BY peso_total DESC;

-- C3. Subconsulta correlacionada: último movimiento de cada dispositivo.
SELECT d.codigo, h.hacia AS ultimo_estado, h.fecha
FROM dispositivo d
JOIN historial h ON h.dispositivo_id = d.id
WHERE h.fecha = (SELECT max(h2.fecha) FROM historial h2 WHERE h2.dispositivo_id = d.id);

-- C4. Subconsulta con NOT EXISTS: dispositivos sin ninguna evidencia (pendientes de documentar).
SELECT d.codigo, d.estado
FROM dispositivo d
WHERE NOT EXISTS (SELECT 1 FROM evidencia v WHERE v.dispositivo_id = d.id);

-- C5. LEFT JOIN + COALESCE: centros sin equipos también aparecen (inventario completo).
SELECT c.nombre, c.tipo, count(d.id) AS equipos, coalesce(sum(d.peso_kg), 0) AS kg
FROM centro c
LEFT JOIN dispositivo d ON d.centro_id = c.id
GROUP BY c.id
ORDER BY kg DESC;

-- C6. CTE + función de ventana: tiempo que pasó cada equipo en cada estado.
WITH pasos AS (
    SELECT dispositivo_id, hacia, fecha,
           lead(fecha) OVER (PARTITION BY dispositivo_id ORDER BY fecha) AS siguiente
    FROM historial
)
SELECT d.codigo, p.hacia AS estado, coalesce(p.siguiente, now()) - p.fecha AS duracion
FROM pasos p
JOIN dispositivo d ON d.id = p.dispositivo_id
ORDER BY d.codigo, p.fecha;

-- C7. Rutas con más del 80 % de su capacidad mensual usada (alerta logística).
SELECT origen, destino, usado_kg, capacidad_kg, round(100 * usado_kg / capacidad_kg, 1) AS uso
FROM v_rutas
WHERE usado_kg > 0.8 * capacidad_kg;

-- C8. Matriz de destino por clasificación (RN-04): cuántos equipos terminaron en cada tipo de centro.
SELECT d.clasificacion, c.tipo AS tipo_destino, count(*) AS equipos
FROM dispositivo d
JOIN centro c ON c.id = d.centro_id
WHERE d.clasificacion IS NOT NULL
GROUP BY ROLLUP (d.clasificacion, c.tipo)
ORDER BY d.clasificacion NULLS LAST, c.tipo NULLS LAST;

-- C9. Productividad de técnicos: evaluaciones por persona en los últimos 30 días.
SELECT u.nombre, count(*) AS evaluaciones
FROM evaluacion ev
JOIN usuario u ON u.id = ev.tecnico_id
WHERE ev.fecha >= now() - interval '30 days'
GROUP BY u.nombre
ORDER BY evaluaciones DESC;

-- C10. Último resultado de flujo máximo por escenario (DISTINCT ON).
SELECT DISTINCT ON (e.id) e.nombre, r.flujo_maximo, r.fecha
FROM escenario e
JOIN resultado_flujo r ON r.escenario_id = e.id
ORDER BY e.id, r.fecha DESC;
