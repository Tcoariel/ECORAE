-- EcoRAEE Cloud · Catálogos y datos sintéticos (sin datos personales reales).
-- Las claves de los usuarios las asigna bootstrap.py; aquí quedan bloqueadas.
SET search_path = ecoraee;

INSERT INTO rol VALUES
 ('admin', 'Administrador'), ('generador', 'Generador'), ('operador', 'Operador de centro'),
 ('tecnico', 'Técnico evaluador'), ('coordinador', 'Coordinador logístico'),
 ('gestor', 'Reacondicionador o reciclador'), ('beneficiario', 'Entidad beneficiaria');

INSERT INTO estado VALUES
 ('registrado', 'Registrado', 1), ('recolectado', 'Recolectado', 2), ('evaluado', 'Evaluado', 3),
 ('en_reacondicionamiento', 'En reacondicionamiento', 4), ('en_reciclaje', 'En reciclaje', 5),
 ('en_disposicion', 'En disposición', 6), ('asignado', 'Asignado', 7), ('valorizado', 'Valorizado', 8),
 ('cerrado', 'Cerrado', 9);

INSERT INTO transicion VALUES
 ('registrado', 'recolectado'), ('recolectado', 'evaluado'),
 ('evaluado', 'en_reacondicionamiento'), ('evaluado', 'en_reciclaje'), ('evaluado', 'en_disposicion'),
 ('en_reacondicionamiento', 'asignado'), ('en_reacondicionamiento', 'en_reciclaje'),
 ('en_reciclaje', 'valorizado'),
 ('asignado', 'cerrado'), ('valorizado', 'cerrado'), ('en_disposicion', 'cerrado');

INSERT INTO centro (nombre, tipo, municipio, capacidad_kg) VALUES
 ('Acopio Norte', 'acopio', 'Quito', 800),
 ('Acopio Sur', 'acopio', 'Quito', 600),
 ('Taller Segunda Vida', 'reacondicionamiento', 'Quito', 300),
 ('Planta de Reciclaje', 'reciclaje', 'Machachi', 2000),
 ('Celda de Disposición', 'disposicion', 'Sangolquí', 1000),
 ('Escuela Comunitaria Luz', 'beneficiario', 'Cayambe', 100);

INSERT INTO arista (origen_id, destino_id, capacidad_kg)
SELECT o.id, d.id, v.capacidad FROM (VALUES
 ('Acopio Norte', 'Acopio Sur', 400),
 ('Acopio Norte', 'Taller Segunda Vida', 150),
 ('Acopio Norte', 'Planta de Reciclaje', 500),
 ('Acopio Sur', 'Taller Segunda Vida', 100),
 ('Acopio Sur', 'Planta de Reciclaje', 300),
 ('Acopio Sur', 'Celda de Disposición', 200),
 ('Taller Segunda Vida', 'Escuela Comunitaria Luz', 80),
 ('Taller Segunda Vida', 'Planta de Reciclaje', 60)
) AS v(origen, destino, capacidad)
JOIN centro o ON o.nombre = v.origen
JOIN centro d ON d.nombre = v.destino;

INSERT INTO usuario (usuario, nombre, clave_hash, rol, centro_id)
SELECT v.usuario, v.nombre, '!', v.rol, c.id FROM (VALUES
 ('admin', 'Administración EcoRAEE', 'admin', NULL),
 ('generador', 'Colegio Semilla', 'generador', NULL),
 ('operador', 'Operación Acopio Norte', 'operador', 'Acopio Norte'),
 ('tecnico', 'Técnico evaluador', 'tecnico', NULL),
 ('coordinador', 'Coordinación logística', 'coordinador', NULL),
 ('taller', 'Taller Segunda Vida', 'gestor', 'Taller Segunda Vida'),
 ('reciclaje', 'Planta de Reciclaje', 'gestor', 'Planta de Reciclaje'),
 ('disposicion', 'Celda de Disposición', 'gestor', 'Celda de Disposición'),
 ('escuela', 'Escuela Comunitaria Luz', 'beneficiario', 'Escuela Comunitaria Luz')
) AS v(usuario, nombre, rol, centro)
LEFT JOIN centro c ON c.nombre = v.centro;

INSERT INTO escenario (nombre, descripcion) VALUES
 ('Base', 'Capacidades actuales de la red.'),
 ('Taller ampliado', 'Duplica las rutas hacia el taller de reacondicionamiento.'),
 ('Planta en mantenimiento', 'La planta de reciclaje recibe la mitad.');

INSERT INTO escenario_capacidad
SELECT e.id, a.id, a.capacidad_kg * 2
FROM escenario e, arista a JOIN centro d ON d.id = a.destino_id
WHERE e.nombre = 'Taller ampliado' AND d.nombre = 'Taller Segunda Vida';

INSERT INTO escenario_capacidad
SELECT e.id, a.id, a.capacidad_kg / 2
FROM escenario e, arista a JOIN centro d ON d.id = a.destino_id
WHERE e.nombre = 'Planta en mantenimiento' AND d.nombre = 'Planta de Reciclaje';

-- Un lote de ejemplo registrado por el generador.
INSERT INTO lote (codigo, generador, registrado_por)
SELECT 'LOTE-001', 'Colegio Semilla', id FROM usuario WHERE usuario = 'generador';

INSERT INTO dispositivo (codigo, lote_id, categoria, descripcion, peso_kg)
SELECT v.codigo, l.id, v.categoria, v.descripcion, v.peso FROM (VALUES
 ('EQ-001', 'computo', 'Torre de escritorio', 8.5),
 ('EQ-002', 'pantallas', 'Monitor de 19 pulgadas', 4.2),
 ('EQ-003', 'telefonia', 'Teléfono con batería inflada', 0.3),
 ('EQ-004', 'computo', 'Portátil sin cargador', 2.1)
) AS v(codigo, categoria, descripcion, peso)
CROSS JOIN lote l WHERE l.codigo = 'LOTE-001';
