-- Vistas de nivel diario. Se recrean en cada ejecución.
DROP VIEW IF EXISTS v_dataset_diario;
DROP VIEW IF EXISTS v_clima_diario_rs;
DROP VIEW IF EXISTS v_carga_diaria;

-- Carga diaria: media de los intervalos de 30 min (MW medios = MWmed).
-- Objetivo: val_cargaglobalcons = carga global CONSISTIDA por el ONS
-- (= val_cargaglobal + val_consistencia). Incluye la MMGD desde 2019-02-17
-- y corrige picos de medición de la carga bruta.
-- n_esperados sale de la duración real del día local: 46 (inicio del
-- horario de verano), 48 normal o 50 (fin del horario de verano).
-- Picos de medición: intervalos > 2x o < 0,4x la mediana de su día.
-- (En 2016–2026, casi todos los intervalos están entre 0,5x y 1,6x;
--  ver notebook 01, sección 7.4. No usar el signo de porcentaje aquí:
--  el driver lo interpreta como parámetro.)
CREATE VIEW v_carga_diaria AS
WITH med AS (
    SELECT area, dat_referencia,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY val_cargaglobalcons) AS mediana_dia
    FROM carga_semihoraria
    GROUP BY area, dat_referencia
), agg AS (
    SELECT
        s.area,
        s.dat_referencia AS fecha,
        COUNT(*) FILTER (WHERE val_cargaglobalcons > 2.0 * mediana_dia
                            OR val_cargaglobalcons < 0.4 * mediana_dia)              AS n_picos,
        COUNT(*)                                                                     AS n_intervalos,
        COUNT(*) FILTER (WHERE val_cargaglobalcons IS NULL OR val_cargaglobalcons <= 0) AS n_invalidos,
        AVG(val_cargaglobalcons)                 FILTER (WHERE val_cargaglobalcons > 0) AS carga_mwmed,
        AVG(val_cargaglobal)                     FILTER (WHERE val_cargaglobalcons > 0) AS carga_bruta_mwmed,
        AVG(val_cargaglobalcons - val_cargammgd) FILTER (WHERE val_cargaglobalcons > 0) AS carga_sin_mmgd_mwmed,
        AVG(val_cargammgd)                       FILTER (WHERE val_cargaglobalcons > 0) AS mmgd_mwmed,
        COUNT(*) FILTER (WHERE val_consistencia <> 0)                                AS n_ajustados_ons,
        MIN(val_cargaglobalcons)                                                     AS carga_min_mw,
        MAX(val_cargaglobalcons)                                                     AS carga_max_mw,
        MAX(din_atualizacao)                                                         AS ultima_revision_ons
    FROM carga_semihoraria s
    JOIN med USING (area, dat_referencia)
    GROUP BY s.area, s.dat_referencia
), esp AS (
    SELECT agg.*,
           (EXTRACT(EPOCH FROM ((fecha + 1)::timestamp AT TIME ZONE 'America/Sao_Paulo')
                             - (fecha::timestamp       AT TIME ZONE 'America/Sao_Paulo')) / 1800)::int
               AS n_esperados
    FROM agg
)
SELECT esp.*,
       -- Día válido para el análisis: todos los intervalos, ninguno nulo/0 y sin picos de medición.
       (n_intervalos = n_esperados AND n_invalidos = 0 AND n_picos = 0) AS dia_completo
FROM esp;

-- Temperatura diaria de RS: Porto Alegre sola y media ponderada por población.
CREATE VIEW v_clima_diario_rs AS
SELECT
    c.fecha,
    MAX(c.temp_media) FILTER (WHERE c.ciudad = 'Porto Alegre')       AS temp_media_poa,
    MAX(c.temp_max)   FILTER (WHERE c.ciudad = 'Porto Alegre')       AS temp_max_poa,
    MAX(c.temp_min)   FILTER (WHERE c.ciudad = 'Porto Alegre')       AS temp_min_poa,
    SUM(c.temp_media * k.poblacion_2022) / SUM(k.poblacion_2022)     AS temp_media_pond,
    SUM(c.temp_max   * k.poblacion_2022) / SUM(k.poblacion_2022)     AS temp_max_pond,
    SUM(c.temp_min   * k.poblacion_2022) / SUM(k.poblacion_2022)     AS temp_min_pond,
    COUNT(c.temp_media)                                              AS n_ciudades
FROM clima_diario c
JOIN ciudades k USING (ciudad)
GROUP BY c.fecha;

-- Dataset diario para el análisis: carga + clima + calendario.
-- Las banderas de modelado (COVID, inundaciones, división train/val/test)
-- se añaden en Python para que estén versionadas junto al análisis.
CREATE VIEW v_dataset_diario AS
SELECT
    d.fecha,
    d.carga_mwmed,
    d.carga_bruta_mwmed,
    d.carga_sin_mmgd_mwmed,
    d.mmgd_mwmed,
    d.dia_completo,
    d.n_picos,
    d.n_intervalos,
    d.n_esperados,
    cl.temp_media_poa, cl.temp_max_poa, cl.temp_min_poa,
    cl.temp_media_pond, cl.temp_max_pond, cl.temp_min_pond,
    cl.n_ciudades,
    EXTRACT(ISODOW FROM d.fecha)::int AS dia_semana,   -- 1 = lunes ... 7 = domingo
    EXTRACT(MONTH  FROM d.fecha)::int AS mes,
    EXTRACT(YEAR   FROM d.fecha)::int AS anio,
    COALESCE(f.es_feriado, false)     AS es_feriado,      -- nacional o estadual
    COALESCE(f.es_facultativo, false) AS es_facultativo,
    f.nombres                         AS nombre_feriado,
    (d.fecha >= DATE '2019-02-17')    AS con_mmgd          -- cambio de medición del ONS
FROM v_carga_diaria d
LEFT JOIN v_clima_diario_rs cl USING (fecha)
LEFT JOIN (
    SELECT fecha,
           bool_or(tipo IN ('nacional', 'estadual')) AS es_feriado,
           bool_or(tipo = 'facultativo') AND NOT bool_or(tipo IN ('nacional', 'estadual')) AS es_facultativo,
           string_agg(nombre, ' / ' ORDER BY nombre)  AS nombres
    FROM feriados
    GROUP BY fecha
) f USING (fecha)
WHERE d.area = 'RS';
