# Phase 1: Exploring the data sources

Exploration date: 2026-11-28. Nothing was loaded into Neon.

## 1. ONS: verified-load API (*carga verificada*), RS area

- **Endpoint:** `GET https://apicarga.ons.org.br/prd/cargaverificada?dat_inicio=YYYY-MM-DD&dat_fim=YYYY-MM-DD&cod_areacarga=RS`
- **Resolution:** half-hourly, 48 rows on a normal day.
- **Columns** (original Portuguese names): `cod_areacarga`, `din_atualizacao`, `dat_referencia`, `din_referenciautc`, `val_cargaglobal`, `val_cargaglobalcons`, `val_cargaglobalsmmgd`, `val_cargasupervisionada`, `val_carganaosupervisionada`, `val_cargammgd`, `val_consistencia`.
- **History:** continuous data since **2016-01-01**. There is nothing between 2000 and 2015, except one isolated day (2010-01-01), which is discarded.
- **Latest data:** the current day. But half hours that have not happened yet come with **`val_cargaglobal = 0.0`**.

### Problems found and how they are handled

| Problem | Evidence | What Phase 2 does |
|---|---|---|
| **Invalid JSON** | Until Feb 2019 the MMGD fields are empty (`"val_cargammgd": ,`) | Replace `: ,` with `: null,` before parsing |
| **Silent truncation** | Requesting a full year returns HTTP 200 and only 105 days (~5,000 rows). Requesting two years returns 104 days | Download **month by month** and check that every day of the month arrives |
| **Incomplete days with zeros** | Today: 48 rows, but the afternoon is `0.0` | Count intervals with load > 0. Flag and exclude incomplete days |
| **Time zone / daylight saving time** | `din_referenciautc` is in UTC and `dat_referencia` is the **local** date. 2018-11-04 has 46 rows and 2019-02-16 has 50 | Aggregate by `dat_referencia` using the **mean** MW (average load), not the sum, so 23 h or 25 h days are not biased. The "expected number of intervals" is computed with `America/Sao_Paulo` |
| **ONS revisions** | `din_atualizacao` ranges from 2020 to 2026: the series was reprocessed (for example, 2023 onwards on 2026-08-14) | Store `din_atualizacao` in Neon and record the download time |

### MMGD (micro- and mini-distributed generation)

MMGD is the ONS estimate of small-scale distributed generation, mostly rooftop solar.

- Until **2019-02-16** the MMGD fields are empty. From **2019-02-17** on they have values.
- `val_cargaglobal = val_cargaglobalsmmgd + val_cargammgd` holds. In other words, since that date the "global load" **includes** an MMGD estimate.
- It grows a lot. Average of the 15th day of each month:

| Date | Global load | MMGD | % |
|---|---|---|---|
| 2019-07-15 | 3,863 MW | 17 MW | 0.4 % |
| 2022-01-15 | 5,154 MW | 266 MW | 5 % |
| 2024-01-15 | 5,318 MW | 662 MW | 12 % |
| 2026-01-15 | 6,521 MW | 977 MW | 15 % |

- **Consequence:** the series has a **metering change on 2019-02-17**. The jump is small on that day, but the difference grows over the years. The load "excluding MMGD" (what the grid sees) also depends on solar radiation, which is correlated with temperature.

## 2. Open-Meteo Archive (RS cities)

- `https://archive-api.open-meteo.com/v1/archive`, `daily=temperature_2m_mean,max,min`, `timezone=America/Sao_Paulo`.
- One request per city returns the full 2016–2026 period (3,985 days, no nulls).

| City | Elevation | Mean T 2016–2026 |
|---|---|---|
| Porto Alegre | 15 m | 19.9 °C |
| Caxias do Sul | 783 m | 16.5 °C |
| Pelotas | 10 m | 18.6 °C |
| Santa Maria | 154 m | 19.4 °C |

- **Caveat:** it returns data up to *today*. The last days probably come from models or forecasts that are corrected later, so the data is cut at the last complete month.
- Caxias do Sul is 3 °C cooler because of its elevation, so weighting by population mixes different climates. The choice between "Porto Alegre only" and "4 population-weighted cities" is made **with validation**, never with the test. Populations come from the IBGE 2022 Census in Phase 2.

## 3. Final proposal for the period and date-based split

The data starts in 2016, not in 2015 as the original plan assumed.

| Split | Dates | Use |
|---|---|---|
| Training | 2016-01-01 → 2022-12-31 | Fit the models |
| Validation | 2023-01-01 → 2023-12-31 | Choose variables, CDD/HDD thresholds and cities |
| Floods (separate) | 2024-01-01 → 2024-12-31 | Phase 4. Not part of validation or test |
| Final test | 2025-01-01 → 2026-10-31 | Evaluated once, after refitting on train + validation |

To flag with indicator variables: COVID (Mar–Jun 2020) and the MMGD change (from 2019-02-17).

## 4. Pending decision: which load to use as the target

- **A) `val_cargaglobal` (recommended):** total demand, including the estimated MMGD. It is the closest thing to "demand" as the project asks. Drawback: since 2019 it includes an *estimate*, and before that it does not. Before 2019 MMGD was very small (under 0.5 %), so the bias is small.
- **B) `val_cargaglobalsmmgd`:** the load the grid sees. It only exists from 2019-02-17 (before that it equals the global load), and it mixes in the effect of the sun.
- In both cases the EDA checks for a jump in Feb 2019, and an MMGD indicator variable is tested with validation.

**Decision (2026-11-30):** option A. In Phase 2 the target was refined to
`val_cargaglobalcons`, the *consistida* (corrected) global load: `val_cargaglobal + val_consistencia`.
It is the same concept (total demand including MMGD), but with the ONS corrections applied.
The raw load has metering spikes (up to 15,672 MW) that the corrected series fixes.
`val_consistencia` is in MW: it is not a 0/1 flag.
