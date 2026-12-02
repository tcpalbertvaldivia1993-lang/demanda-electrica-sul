-- Daily-level views. Recreated on every run.
DROP VIEW IF EXISTS v_daily_dataset;
DROP VIEW IF EXISTS v_weather_daily_rs;
DROP VIEW IF EXISTS v_load_daily;

-- Daily load: mean of the 30-min intervals (average MW).
-- Target: val_cargaglobalcons = global load CORRECTED (consistida) by the ONS
-- (= val_cargaglobal + val_consistencia). It includes MMGD since 2019-02-17
-- and corrects metering spikes in the raw load.
-- n_expected comes from the real length of the local day: 46 (start of
-- daylight saving time), 48 normally, or 50 (end of daylight saving time).
-- Metering spikes: intervals above 2x or below 0.4x their day's median.
-- (In 2016–2026 almost every interval lies between 0.5x and 1.6x;
--  see notebook 01, section 7.4. Do not use the percent sign here:
--  the driver reads it as a parameter.)
CREATE VIEW v_load_daily AS
WITH med AS (
    SELECT area, dat_referencia,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY val_cargaglobalcons) AS day_median
    FROM ons_load_halfhourly
    GROUP BY area, dat_referencia
), agg AS (
    SELECT
        s.area,
        s.dat_referencia AS date,
        COUNT(*) FILTER (WHERE val_cargaglobalcons > 2.0 * day_median
                            OR val_cargaglobalcons < 0.4 * day_median)               AS n_spikes,
        COUNT(*)                                                                     AS n_intervals,
        COUNT(*) FILTER (WHERE val_cargaglobalcons IS NULL OR val_cargaglobalcons <= 0) AS n_invalid,
        AVG(val_cargaglobalcons)                 FILTER (WHERE val_cargaglobalcons > 0) AS load_mw,
        AVG(val_cargaglobal)                     FILTER (WHERE val_cargaglobalcons > 0) AS load_raw_mw,
        AVG(val_cargaglobalcons - val_cargammgd) FILTER (WHERE val_cargaglobalcons > 0) AS load_excl_mmgd_mw,
        AVG(val_cargammgd)                       FILTER (WHERE val_cargaglobalcons > 0) AS mmgd_mw,
        COUNT(*) FILTER (WHERE val_consistencia <> 0)                                AS n_ons_adjusted,
        MIN(val_cargaglobalcons)                                                     AS load_min_mw,
        MAX(val_cargaglobalcons)                                                     AS load_max_mw,
        MAX(din_atualizacao)                                                         AS ons_last_revision
    FROM ons_load_halfhourly s
    JOIN med USING (area, dat_referencia)
    GROUP BY s.area, s.dat_referencia
), exp AS (
    SELECT agg.*,
           (EXTRACT(EPOCH FROM ((date + 1)::timestamp AT TIME ZONE 'America/Sao_Paulo')
                             - (date::timestamp       AT TIME ZONE 'America/Sao_Paulo')) / 1800)::int
               AS n_expected
    FROM agg
)
SELECT exp.*,
       -- Day valid for analysis: every interval present, none null/0 and no metering spikes.
       (n_intervals = n_expected AND n_invalid = 0 AND n_spikes = 0) AS complete_day
FROM exp;

-- Daily RS temperature: Porto Alegre alone and the population-weighted mean.
CREATE VIEW v_weather_daily_rs AS
SELECT
    w.date,
    MAX(w.temp_mean) FILTER (WHERE w.city = 'Porto Alegre')         AS temp_mean_poa,
    MAX(w.temp_max)  FILTER (WHERE w.city = 'Porto Alegre')         AS temp_max_poa,
    MAX(w.temp_min)  FILTER (WHERE w.city = 'Porto Alegre')         AS temp_min_poa,
    SUM(w.temp_mean * c.population_2022) / SUM(c.population_2022)   AS temp_mean_wtd,
    SUM(w.temp_max  * c.population_2022) / SUM(c.population_2022)   AS temp_max_wtd,
    SUM(w.temp_min  * c.population_2022) / SUM(c.population_2022)   AS temp_min_wtd,
    COUNT(w.temp_mean)                                              AS n_cities
FROM weather_daily w
JOIN cities c USING (city)
GROUP BY w.date;

-- Daily dataset for the analysis: load + weather + calendar.
-- Modelling flags (COVID, floods, train/val/test split) are added in
-- Python so they are versioned together with the analysis.
CREATE VIEW v_daily_dataset AS
SELECT
    d.date,
    d.load_mw,
    d.load_raw_mw,
    d.load_excl_mmgd_mw,
    d.mmgd_mw,
    d.complete_day,
    d.n_spikes,
    d.n_intervals,
    d.n_expected,
    w.temp_mean_poa, w.temp_max_poa, w.temp_min_poa,
    w.temp_mean_wtd, w.temp_max_wtd, w.temp_min_wtd,
    w.n_cities,
    EXTRACT(ISODOW FROM d.date)::int AS weekday,         -- 1 = Monday ... 7 = Sunday
    EXTRACT(MONTH  FROM d.date)::int AS month,
    EXTRACT(YEAR   FROM d.date)::int AS year,
    COALESCE(h.is_holiday, false)          AS is_holiday,          -- national or state
    COALESCE(h.is_optional_holiday, false) AS is_optional_holiday,
    h.names                                AS holiday_name,
    (d.date >= DATE '2019-02-17')          AS includes_mmgd        -- ONS metering change
FROM v_load_daily d
LEFT JOIN v_weather_daily_rs w USING (date)
LEFT JOIN (
    SELECT date,
           bool_or(type IN ('national', 'state')) AS is_holiday,
           bool_or(type = 'optional') AND NOT bool_or(type IN ('national', 'state')) AS is_optional_holiday,
           string_agg(name, ' / ' ORDER BY name)  AS names
    FROM holidays
    GROUP BY date
) h USING (date)
WHERE d.area = 'RS';
