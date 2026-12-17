-- RN-09 (sale de Innovación en la Sociedad, matriz de riesgos: "Discos con información del donante").
-- Toda evaluación declara qué pasó con los datos del equipo. Un equipo que vuelve a manos de personas
-- (reutilizable o reparable) debe tener los datos borrados o no tener almacenamiento: solo lo que va a
-- reciclaje o disposición puede dejar la destrucción del disco para la planta.
-- Migración idempotente: bootstrap la aplica siempre, también sobre una base ya creada.
SET search_path TO ecoraee;

ALTER TABLE evaluacion ADD COLUMN IF NOT EXISTS borrado_datos TEXT NOT NULL DEFAULT 'sin_almacenamiento';
ALTER TABLE evaluacion ALTER COLUMN borrado_datos DROP DEFAULT;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'evaluacion_borrado_valido') THEN
        ALTER TABLE evaluacion ADD CONSTRAINT evaluacion_borrado_valido
            CHECK (borrado_datos IN ('borrado_seguro', 'sin_almacenamiento', 'destruccion_en_planta'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'evaluacion_rn09_borrado') THEN
        ALTER TABLE evaluacion ADD CONSTRAINT evaluacion_rn09_borrado
            CHECK (clasificacion IN ('reciclable', 'no_recuperable') OR borrado_datos <> 'destruccion_en_planta');
    END IF;
END $$;

COMMENT ON COLUMN evaluacion.borrado_datos IS
    'RN-09: borrado_seguro | sin_almacenamiento | destruccion_en_planta (solo si va a reciclaje o disposición)';
