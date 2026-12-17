-- EcoRAEE Cloud · Reglas de negocio con triggers y funciones (RF-BD-05).
-- La API indica quién opera con:  SELECT set_config('ecoraee.usuario', '<id>', true);
SET search_path = ecoraee;

CREATE FUNCTION usuario_actual() RETURNS INTEGER LANGUAGE sql STABLE AS $$
    SELECT nullif(current_setting('ecoraee.usuario', true), '')::INTEGER
$$;

-- RN-01 y CP-03: solo se permiten transiciones de la tabla `transicion`, y cada cambio queda en el historial.
CREATE FUNCTION validar_estado() RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND NEW.estado <> OLD.estado
       AND NOT EXISTS (SELECT 1 FROM transicion WHERE desde = OLD.estado AND hacia = NEW.estado) THEN
        RAISE EXCEPTION 'Transición no permitida: % a %', OLD.estado, NEW.estado;
    END IF;
    RETURN NEW;
END $$;

CREATE FUNCTION registrar_historial() RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'INSERT' OR NEW.estado <> OLD.estado THEN
        INSERT INTO historial (dispositivo_id, desde, hacia, centro_id, usuario_id)
        VALUES (NEW.id, CASE WHEN TG_OP = 'UPDATE' THEN OLD.estado END, NEW.estado, NEW.centro_id, usuario_actual());
    END IF;
    RETURN NULL;
END $$;

CREATE TRIGGER dispositivo_estado BEFORE UPDATE ON dispositivo
    FOR EACH ROW EXECUTE FUNCTION validar_estado();
CREATE TRIGGER dispositivo_historial AFTER INSERT OR UPDATE OF estado ON dispositivo
    FOR EACH ROW EXECUTE FUNCTION registrar_historial();

-- RN-02: solo un técnico registra evaluaciones; la evaluación clasifica el dispositivo.
CREATE FUNCTION aplicar_evaluacion() RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM usuario WHERE id = NEW.tecnico_id AND rol = 'tecnico' AND activo) THEN
        RAISE EXCEPTION 'Solo un técnico puede evaluar (RN-02)';
    END IF;
    UPDATE dispositivo SET clasificacion = NEW.clasificacion, estado = 'evaluado'
    WHERE id = NEW.dispositivo_id AND estado IN ('recolectado', 'evaluado');
    IF NOT FOUND THEN
        RAISE EXCEPTION 'El dispositivo debe estar recolectado para evaluarlo';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER evaluacion_aplicar BEFORE INSERT ON evaluacion
    FOR EACH ROW EXECUTE FUNCTION aplicar_evaluacion();

-- RN-05: la suma de kg enviados por una arista en el mes no supera su capacidad.
CREATE FUNCTION capacidad_disponible(p_arista INTEGER) RETURNS NUMERIC LANGUAGE sql STABLE AS $$
    SELECT a.capacidad_kg - coalesce((
        SELECT sum(t.peso_kg) FROM transferencia t
        WHERE t.arista_id = a.id AND date_trunc('month', t.salida) = date_trunc('month', now())
    ), 0)
    FROM arista a WHERE a.id = p_arista
$$;

CREATE FUNCTION validar_capacidad() RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    -- Bloquear la arista evita que dos transferencias simultáneas superen la capacidad.
    PERFORM 1 FROM arista WHERE id = NEW.arista_id FOR UPDATE;
    IF NEW.peso_kg > capacidad_disponible(NEW.arista_id) THEN
        RAISE EXCEPTION 'La ruta no tiene capacidad este mes (RN-05)';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER transferencia_capacidad BEFORE INSERT ON transferencia
    FOR EACH ROW EXECUTE FUNCTION validar_capacidad();

-- RN-03 y RN-06: recibir una transferencia exige evidencia y mueve el dispositivo en una sola transacción.
CREATE FUNCTION recibir_transferencia(p_transferencia INTEGER, p_usuario INTEGER) RETURNS VOID
LANGUAGE plpgsql AS $$
DECLARE
    t transferencia%ROWTYPE;
    destino centro%ROWTYPE;
BEGIN
    SELECT * INTO t FROM transferencia WHERE id = p_transferencia AND estado = 'en_transito' FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'La transferencia no está en tránsito';
    END IF;
    SELECT c.* INTO destino FROM centro c JOIN arista a ON a.destino_id = c.id WHERE a.id = t.arista_id;
    IF NOT EXISTS (SELECT 1 FROM usuario WHERE id = p_usuario AND centro_id = destino.id) THEN
        RAISE EXCEPTION 'Solo personal del centro de destino puede recibir (RN-03)';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM evidencia WHERE transferencia_id = t.id) THEN
        RAISE EXCEPTION 'Sube una evidencia antes de confirmar la llegada (RN-03)';
    END IF;

    UPDATE transferencia SET estado = 'recibida', recibida_por = p_usuario, llegada = now() WHERE id = t.id;
    UPDATE dispositivo SET centro_id = destino.id,
        estado = CASE destino.tipo
            WHEN 'reacondicionamiento' THEN 'en_reacondicionamiento'
            WHEN 'reciclaje' THEN 'en_reciclaje'
            WHEN 'disposicion' THEN 'en_disposicion'
            WHEN 'beneficiario' THEN 'asignado'
            ELSE estado END
    WHERE id = t.dispositivo_id;
END $$;

-- Auditoría de cambios en dispositivos, evaluaciones y transferencias.
CREATE FUNCTION auditar() RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO auditoria (tabla, registro, accion, usuario_id, datos)
    VALUES (TG_TABLE_NAME, NEW.id::TEXT, TG_OP, usuario_actual(), to_jsonb(NEW));
    RETURN NULL;
END $$;

CREATE TRIGGER dispositivo_auditoria AFTER INSERT OR UPDATE ON dispositivo
    FOR EACH ROW EXECUTE FUNCTION auditar();
CREATE TRIGGER evaluacion_auditoria AFTER INSERT ON evaluacion
    FOR EACH ROW EXECUTE FUNCTION auditar();
CREATE TRIGGER transferencia_auditoria AFTER INSERT OR UPDATE ON transferencia
    FOR EACH ROW EXECUTE FUNCTION auditar();
