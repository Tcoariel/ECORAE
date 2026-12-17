-- EcoRAEE Cloud · Transacciones, ROLLBACK y reglas de negocio (evidencia para el curso de Base de Datos).
-- Cada bloque termina en ROLLBACK: los datos de ejemplo quedan iguales.
--   psql -f 07_transacciones.sql
SET search_path = ecoraee;

-- T1. Atomicidad: registrar un lote con dos equipos. Si un equipo falla, no se guarda nada.
BEGIN;
INSERT INTO lote (codigo, generador, registrado_por)
VALUES ('LOTE-T1', 'Colegio de prueba', (SELECT id FROM usuario WHERE usuario = 'generador'));
INSERT INTO dispositivo (codigo, lote_id, categoria, peso_kg)
VALUES ('T1-A', currval('lote_id_seq'), 'computo', 3.0);
-- Peso negativo: viola CHECK (peso_kg > 0).
INSERT INTO dispositivo (codigo, lote_id, categoria, peso_kg)
VALUES ('T1-B', currval('lote_id_seq'), 'computo', -1);
ROLLBACK;
SELECT count(*) AS lotes_t1 FROM lote WHERE codigo = 'LOTE-T1';  -- 0

-- T2. Máquina de estados (RN-02): saltar directo a 'cerrado' sin pasar por los estados intermedios lo bloquea el trigger.
BEGIN;
UPDATE dispositivo SET estado = 'cerrado', fecha_cierre = current_date WHERE codigo = 'EQ-002';
ROLLBACK;

-- T3. Una transición válida deja huella en el historial (RN-01), y ROLLBACK también la deshace.
BEGIN;
SELECT set_config('ecoraee.usuario', (SELECT id::text FROM usuario WHERE usuario = 'operador'), true);
UPDATE dispositivo SET estado = 'recolectado', centro_id = 1 WHERE codigo = 'EQ-002' AND estado = 'registrado';
SELECT desde, hacia, fecha FROM historial
WHERE dispositivo_id = (SELECT id FROM dispositivo WHERE codigo = 'EQ-002') ORDER BY fecha;
ROLLBACK;

-- T4. Capacidad de rutas (RN-05): un traslado más pesado que la capacidad libre se rechaza.
BEGIN;
UPDATE arista SET capacidad_kg = 1 WHERE id = 1;
SELECT set_config('ecoraee.usuario', (SELECT id::text FROM usuario WHERE usuario = 'coordinador'), true);
INSERT INTO transferencia (dispositivo_id, arista_id, peso_kg, autorizada_por)
SELECT d.id, 1, d.peso_kg, (SELECT id FROM usuario WHERE usuario = 'coordinador')
FROM dispositivo d WHERE d.codigo = 'EQ-001';
ROLLBACK;

-- T5. SAVEPOINT: se descarta solo la parte que falló y se conserva lo anterior (al final, ROLLBACK igual).
BEGIN;
UPDATE centro SET capacidad_kg = capacidad_kg + 100 WHERE nombre = 'Acopio Norte';
SAVEPOINT antes_de_error;
UPDATE centro SET capacidad_kg = -5 WHERE nombre = 'Acopio Sur';   -- falla: CHECK capacidad_kg > 0
ROLLBACK TO SAVEPOINT antes_de_error;
SELECT nombre, capacidad_kg FROM centro WHERE tipo = 'acopio';    -- Norte +100, Sur sin cambio
ROLLBACK;

-- T6. Concurrencia: validar_capacidad() bloquea la arista con SELECT ... FOR UPDATE.
-- Para verlo, abrir dos sesiones psql y ejecutar en ambas, a la vez:
--   BEGIN; SELECT * FROM arista WHERE id = 1 FOR UPDATE;
-- La segunda sesión espera hasta que la primera haga COMMIT o ROLLBACK, así dos
-- coordinadores no pueden pasarse de la capacidad mensual de la misma ruta.
