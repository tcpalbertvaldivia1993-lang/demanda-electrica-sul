-- Esquema base. Idempotente: se puede ejecutar varias veces.

-- Carga semihoraria del ONS, tal como llega (nombres originales de la API).
CREATE TABLE IF NOT EXISTS carga_semihoraria (
    area                        TEXT             NOT NULL,
    din_referenciautc           TIMESTAMPTZ      NOT NULL,  -- fin del intervalo de 30 min, en UTC
    dat_referencia              DATE             NOT NULL,  -- fecha LOCAL (America/Sao_Paulo)
    val_cargaglobal             DOUBLE PRECISION,           -- MW; incluye MMGD desde 2019-02-17
    val_cargaglobalcons         DOUBLE PRECISION,
    val_cargaglobalsmmgd        DOUBLE PRECISION,           -- sin MMGD (NULL antes de 2019-02-17)
    val_cargasupervisionada     DOUBLE PRECISION,
    val_carganaosupervisionada  DOUBLE PRECISION,
    val_cargammgd               DOUBLE PRECISION,           -- MMGD estimada (NULL antes de 2019-02-17)
    val_consistencia            DOUBLE PRECISION,           -- MW; casi siempre 0 (ajuste de consistencia del ONS)
    din_atualizacao             TIMESTAMPTZ,                -- última revisión del ONS
    descargado_en               TIMESTAMPTZ      NOT NULL,
    PRIMARY KEY (area, din_referenciautc)
);
CREATE INDEX IF NOT EXISTS ix_carga_fecha ON carga_semihoraria (area, dat_referencia);

-- Registro de cada mes descargado (para detectar truncamientos).
CREATE TABLE IF NOT EXISTS log_descarga_ons (
    area                        TEXT     NOT NULL,
    mes                         DATE     NOT NULL,
    filas                       INTEGER  NOT NULL,
    dias_esperados              INTEGER  NOT NULL,
    dias_recibidos              INTEGER  NOT NULL,
    duplicados                  INTEGER  NOT NULL,
    truncado_primera_respuesta  BOOLEAN  NOT NULL,
    desde_cache                 BOOLEAN  NOT NULL,
    ok                          BOOLEAN  NOT NULL,
    registrado_en               TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (area, mes)
);

CREATE TABLE IF NOT EXISTS ciudades (
    ciudad          TEXT PRIMARY KEY,
    latitud         DOUBLE PRECISION NOT NULL,
    longitud        DOUBLE PRECISION NOT NULL,
    poblacion_2022  INTEGER NOT NULL,  -- IBGE, Censo 2022
    cod_ibge        TEXT NOT NULL,
    elevacion_m     DOUBLE PRECISION   -- elevación del punto de rejilla de Open-Meteo
);

CREATE TABLE IF NOT EXISTS clima_diario (
    fecha       DATE NOT NULL,
    ciudad      TEXT NOT NULL REFERENCES ciudades (ciudad),
    temp_media  DOUBLE PRECISION,
    temp_max    DOUBLE PRECISION,
    temp_min    DOUBLE PRECISION,
    PRIMARY KEY (fecha, ciudad)
);

CREATE TABLE IF NOT EXISTS feriados (
    fecha   DATE NOT NULL,
    nombre  TEXT NOT NULL,
    tipo    TEXT NOT NULL CHECK (tipo IN ('nacional', 'estadual', 'facultativo')),
    PRIMARY KEY (fecha, nombre)
);
