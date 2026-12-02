-- Base schema. Idempotent: it can be run many times.

-- Half-hourly ONS load, as received (the API's original Portuguese field names).
CREATE TABLE IF NOT EXISTS ons_load_halfhourly (
    area                        TEXT             NOT NULL,
    din_referenciautc           TIMESTAMPTZ      NOT NULL,  -- END of the 30-min interval, in UTC
    dat_referencia              DATE             NOT NULL,  -- LOCAL date (America/Sao_Paulo)
    val_cargaglobal             DOUBLE PRECISION,           -- MW; includes MMGD since 2019-02-17
    val_cargaglobalcons         DOUBLE PRECISION,           -- MW; global load as corrected (consistida) by the ONS
    val_cargaglobalsmmgd        DOUBLE PRECISION,           -- excluding MMGD (NULL before 2019-02-17)
    val_cargasupervisionada     DOUBLE PRECISION,           -- supervised load
    val_carganaosupervisionada  DOUBLE PRECISION,           -- non-supervised load
    val_cargammgd               DOUBLE PRECISION,           -- estimated MMGD (NULL before 2019-02-17)
    val_consistencia            DOUBLE PRECISION,           -- MW; almost always 0 (ONS consistency adjustment)
    din_atualizacao             TIMESTAMPTZ,                -- latest ONS revision
    downloaded_at               TIMESTAMPTZ      NOT NULL,
    PRIMARY KEY (area, din_referenciautc)
);
CREATE INDEX IF NOT EXISTS ix_ons_load_date ON ons_load_halfhourly (area, dat_referencia);

-- One row per downloaded month (to detect truncation).
CREATE TABLE IF NOT EXISTS ons_download_log (
    area                        TEXT     NOT NULL,
    month                       DATE     NOT NULL,
    rows                        INTEGER  NOT NULL,
    expected_days               INTEGER  NOT NULL,
    received_days               INTEGER  NOT NULL,
    duplicates                  INTEGER  NOT NULL,
    truncated_first_response    BOOLEAN  NOT NULL,
    from_cache                  BOOLEAN  NOT NULL,
    ok                          BOOLEAN  NOT NULL,
    logged_at                   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (area, month)
);

CREATE TABLE IF NOT EXISTS cities (
    city             TEXT PRIMARY KEY,
    latitude         DOUBLE PRECISION NOT NULL,
    longitude        DOUBLE PRECISION NOT NULL,
    population_2022  INTEGER NOT NULL,  -- IBGE, 2022 Census
    ibge_code        TEXT NOT NULL,
    elevation_m      DOUBLE PRECISION   -- elevation of the Open-Meteo grid point
);

CREATE TABLE IF NOT EXISTS weather_daily (
    date        DATE NOT NULL,
    city        TEXT NOT NULL REFERENCES cities (city),
    temp_mean   DOUBLE PRECISION,
    temp_max    DOUBLE PRECISION,
    temp_min    DOUBLE PRECISION,
    PRIMARY KEY (date, city)
);

-- Holiday names stay in Portuguese (as returned by the holidays library).
CREATE TABLE IF NOT EXISTS holidays (
    date    DATE NOT NULL,
    name    TEXT NOT NULL,
    type    TEXT NOT NULL CHECK (type IN ('national', 'state', 'optional')),
    PRIMARY KEY (date, name)
);
