CREATE SCHEMA IF NOT EXISTS staging;

DROP TABLE IF EXISTS staging.stg_tickets_kpis;
CREATE TABLE staging.stg_tickets_kpis (
    ticket_key VARCHAR(40) PRIMARY KEY, -- ej. 'NEON-1' o 'MYSQL-9001'
    fuente_origen VARCHAR(30) NOT NULL, -- 'neon_cloud' o 'mysql_on_premise'
    ticket_id INT NOT NULL,
    tenant_id INT NOT NULL,
    categoria VARCHAR(100) NOT NULL,
    agente_nombre VARCHAR(120) NOT NULL,
    ubicacion VARCHAR(150) NOT NULL,
    estado_original VARCHAR(50),
    estado_normalizado VARCHAR(30) NOT NULL, -- 'ABIERTO', 'EN_PROGRESO', 'EN_ESPERA', 'SOLUCIONADO'
    es_cerrado BOOLEAN NOT NULL DEFAULT FALSE,
    contacto_telefono VARCHAR(50),
    fecha_creacion_utc TIMESTAMP NULL,
    fecha_inicio_utc TIMESTAMP NULL,
    fecha_resolucion_utc TIMESTAMP NULL,
    fecha_creacion_col VARCHAR(25),
    fecha_inicio_col VARCHAR(25),
    fecha_resolucion_col VARCHAR(25),
    tiempo_respuesta_min NUMERIC(10, 2),
    tiempo_solucion_min NUMERIC(10, 2),
    csat_rating INT NULL,
    tiene_encuesta BOOLEAN NOT NULL DEFAULT FALSE,
    tiene_evento_nosql BOOLEAN NOT NULL DEFAULT FALSE,
    canal_nosql VARCHAR(50) NULL,
    cargado_en_utc TIMESTAMP NOT NULL DEFAULT (NOW() AT TIME ZONE 'utc')
);

DROP TABLE IF EXISTS staging.stg_eventos_nosql;
CREATE TABLE staging.stg_eventos_nosql (
    event_id VARCHAR(80) PRIMARY KEY,
    source VARCHAR(60),
    tenant_id INT,
    ticket_id INT,
    canal VARCHAR(60),
    wa_message_id VARCHAR(150),
    ingested_at_utc TIMESTAMP NULL,
    cargado_en_utc TIMESTAMP NOT NULL DEFAULT (NOW() AT TIME ZONE 'utc')
);