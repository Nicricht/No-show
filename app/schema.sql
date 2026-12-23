PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS centro (
 id TEXT PRIMARY KEY, nombre TEXT NOT NULL, codigo_deis TEXT NOT NULL,
 region_codigo TEXT NOT NULL, comuna_codigo TEXT NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS paciente (id TEXT PRIMARY KEY, tipo_identificador TEXT) STRICT;
CREATE TABLE IF NOT EXISTS especialidad (codigo TEXT PRIMARY KEY, nombre TEXT NOT NULL) STRICT;
CREATE TABLE IF NOT EXISTS franja (
 id INTEGER PRIMARY KEY, centro_id TEXT NOT NULL REFERENCES centro(id),
 profesional_id TEXT NOT NULL, box TEXT NOT NULL, inicio TEXT NOT NULL,
 duracion_min INTEGER NOT NULL CHECK(duracion_min>0),
 especialidad_codigo TEXT NOT NULL REFERENCES especialidad(codigo),
 UNIQUE(centro_id,box,inicio)
) STRICT;
CREATE TABLE IF NOT EXISTS cita (
 id TEXT PRIMARY KEY, franja_id INTEGER NOT NULL REFERENCES franja(id),
 paciente_id TEXT NOT NULL REFERENCES paciente(id), tipo_consulta_codigo TEXT,
 estado TEXT NOT NULL CHECK(estado IN ('agendada','confirmada','llego','atendida','cancelada','no_asistio')),
 oferta_origen_id INTEGER UNIQUE REFERENCES oferta(id)
) STRICT;
CREATE UNIQUE INDEX IF NOT EXISTS cita_franja_activa ON cita(franja_id) WHERE estado <> 'cancelada';
CREATE TABLE IF NOT EXISTS solicitud_espera (
 id INTEGER PRIMARY KEY, paciente_id TEXT NOT NULL REFERENCES paciente(id),
 centro_id TEXT NOT NULL REFERENCES centro(id), especialidad_codigo TEXT NOT NULL REFERENCES especialidad(codigo),
 prioridad INTEGER NOT NULL CHECK(prioridad BETWEEN 1 AND 3), fecha_ingreso TEXT NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS asistencia_historica (
 id INTEGER PRIMARY KEY, paciente_id TEXT NOT NULL REFERENCES paciente(id),
 fecha TEXT NOT NULL, estado_final TEXT NOT NULL CHECK(estado_final IN ('asistio','no_asistio','cancelada'))
) STRICT;
CREATE TABLE IF NOT EXISTS evento_cita (
 id INTEGER PRIMARY KEY, cita_id TEXT NOT NULL REFERENCES cita(id), estado_anterior TEXT NOT NULL,
 estado_nuevo TEXT NOT NULL, ocurrido_en TEXT NOT NULL, operador TEXT NOT NULL,
 CHECK((estado_anterior='agendada' AND estado_nuevo IN ('confirmada','cancelada','no_asistio'))
 OR (estado_anterior='confirmada' AND estado_nuevo IN ('llego','cancelada','no_asistio'))
 OR (estado_anterior='llego' AND estado_nuevo='atendida'))
) STRICT;
CREATE UNIQUE INDEX IF NOT EXISTS una_cancelacion ON evento_cita(cita_id) WHERE estado_nuevo='cancelada';
CREATE TABLE IF NOT EXISTS oferta (
 id INTEGER PRIMARY KEY, evento_id INTEGER NOT NULL REFERENCES evento_cita(id),
 solicitud_id INTEGER NOT NULL REFERENCES solicitud_espera(id),
 ofrecida_en TEXT NOT NULL, ofrecida_por TEXT NOT NULL,
 respuesta TEXT CHECK(respuesta IN ('acepta','rechaza','no_contesta')),
 respondida_en TEXT, registrada_por TEXT,
 UNIQUE(evento_id,solicitud_id),
 CHECK((respuesta IS NULL AND respondida_en IS NULL AND registrada_por IS NULL)
 OR (respuesta IS NOT NULL AND respondida_en IS NOT NULL AND registrada_por IS NOT NULL)),
 CHECK(respondida_en IS NULL OR respondida_en>=ofrecida_en)
) STRICT;
CREATE UNIQUE INDEX IF NOT EXISTS oferta_unica ON oferta(evento_id) WHERE respuesta IS NULL OR respuesta='acepta';
CREATE UNIQUE INDEX IF NOT EXISTS espera_aceptada ON oferta(solicitud_id) WHERE respuesta='acepta';
CREATE INDEX IF NOT EXISTS agenda_fecha ON franja(centro_id,inicio);
CREATE INDEX IF NOT EXISTS agenda_prof ON franja(profesional_id,inicio);
CREATE INDEX IF NOT EXISTS cita_paciente ON cita(paciente_id,franja_id);
CREATE INDEX IF NOT EXISTS espera_orden ON solicitud_espera(centro_id,especialidad_codigo,prioridad,fecha_ingreso,id);
CREATE INDEX IF NOT EXISTS historial_riesgo ON asistencia_historica(paciente_id,fecha) WHERE estado_final='no_asistio';
CREATE INDEX IF NOT EXISTS evento_hist ON evento_cita(cita_id,ocurrido_en);
CREATE TRIGGER IF NOT EXISTS franja_overlap BEFORE INSERT ON franja WHEN EXISTS (
 SELECT 1 FROM franja f WHERE ((f.centro_id=NEW.centro_id AND f.box=NEW.box) OR f.profesional_id=NEW.profesional_id)
 AND f.inicio < datetime(NEW.inicio,'+'||NEW.duracion_min||' minutes')
 AND NEW.inicio < datetime(f.inicio,'+'||f.duracion_min||' minutes')
) BEGIN SELECT RAISE(ABORT,'Conflicto de box o profesional'); END;
CREATE TRIGGER IF NOT EXISTS cita_overlap BEFORE INSERT ON cita WHEN NEW.estado<>'cancelada' AND EXISTS (
 SELECT 1 FROM cita c JOIN franja f ON f.id=c.franja_id JOIN franja n ON n.id=NEW.franja_id
 WHERE c.paciente_id=NEW.paciente_id AND c.estado<>'cancelada'
 AND f.inicio<datetime(n.inicio,'+'||n.duracion_min||' minutes')
 AND n.inicio<datetime(f.inicio,'+'||f.duracion_min||' minutes')
) BEGIN SELECT RAISE(ABORT,'Paciente con cita superpuesta'); END;
CREATE TRIGGER IF NOT EXISTS cita_transicion BEFORE UPDATE OF estado ON cita WHEN NOT (
 (OLD.estado='agendada' AND NEW.estado IN ('confirmada','cancelada','no_asistio'))
 OR (OLD.estado='confirmada' AND NEW.estado IN ('llego','cancelada','no_asistio'))
 OR (OLD.estado='llego' AND NEW.estado='atendida')
) BEGIN SELECT RAISE(ABORT,'Transición inválida'); END;
CREATE TRIGGER IF NOT EXISTS oferta_no_borrar BEFORE DELETE ON oferta
 BEGIN SELECT RAISE(ABORT,'Historial de ofertas inmutable'); END;
CREATE TRIGGER IF NOT EXISTS oferta_responder BEFORE UPDATE ON oferta WHEN
 OLD.respuesta IS NOT NULL OR NEW.respuesta IS NULL OR NEW.id<>OLD.id
 OR NEW.evento_id<>OLD.evento_id OR NEW.solicitud_id<>OLD.solicitud_id
 OR NEW.ofrecida_en<>OLD.ofrecida_en OR NEW.ofrecida_por<>OLD.ofrecida_por
 BEGIN SELECT RAISE(ABORT,'Oferta inmutable salvo primera respuesta'); END;
CREATE TRIGGER IF NOT EXISTS evento_no_borrar BEFORE DELETE ON evento_cita
 BEGIN SELECT RAISE(ABORT,'Historial de eventos inmutable'); END;
CREATE TRIGGER IF NOT EXISTS evento_no_editar BEFORE UPDATE ON evento_cita
 BEGIN SELECT RAISE(ABORT,'Historial de eventos inmutable'); END;
