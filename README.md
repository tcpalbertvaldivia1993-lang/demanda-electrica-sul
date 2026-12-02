# How much does temperature help explain daily electricity demand in Rio Grande do Sul?

A portfolio project with linear regression, Python, SQL (Neon/PostgreSQL) and open data from the
ONS (Brazil's national electricity system operator) and Open-Meteo.

**Interactive dashboard:** https://rs-electricity-demand.vercel.app

## Short answer

On the **test set** (Jan 2025 → Oct 2026, 669 days, never used to choose anything):

| Goal | Without temperature | With temperature | Improvement |
|---|---|---|---|
| **Explain** daily load (same calendar) | RMSE 456 MW · R² 0.66 | RMSE **303 MW** · R² **0.85** | **−33 % error** |
| **Forecast** knowing yesterday's load | RMSE 238 MW · R² 0.906 | 236 MW (yesterday's temperature) · 234 MW (same-day temperature, "perfect") | −0.8 % / −1.7 % |

- **To explain demand, temperature helps a lot.** To forecast one day ahead it adds very little,
  because yesterday's load already contains the weather effect.
- **The relationship is not linear:** between 12 and 20 °C temperature does not change load; above 20 °C each °C
  adds about **208 MW** (late 2025), and that sensitivity **grows by about 10.6 MW/°C per year**; below 12 °C
  each °C adds about 62 MW.
- **Temperature alone is not enough** (R² between −0.40 and 0.24 on the test): without calendar or trend it does not beat the mean.

![Temperature vs load](figures/fig02_temperature_vs_load.png)

## Data

| Source | What | Detail |
|---|---|---|
| [ONS – verified-load API](https://apicarga.ons.org.br/prd/cargaverificada) (*carga verificada*) | **RS** area load, every 30 min | 2016-01-01 → 2026-10-31 · 189,938 intervals |
| [Open-Meteo Archive](https://open-meteo.com/en/docs/historical-weather-api) | Daily mean/max/min temperature | Porto Alegre, Caxias do Sul, Pelotas, Santa Maria |
| IBGE, 2022 Census (table 4709) | Population of each city | Weights for the weighted mean temperature |
| `holidays` library | National, RS state and optional holidays | 190 records |

**Target variable:** daily mean of `val_cargaglobalcons` (the ONS global load *consistida*, i.e. corrected, in average MW).
It includes the estimated **MMGD** (*micro- and mini-distributed generation*, mostly rooftop solar) since 2019-02-17.

### Data problems found (and how they were handled)

| Problem | Treatment |
|---|---|
| Invalid JSON before 2019 (empty MMGD fields) | Fixed to `null` before parsing |
| Silent truncation on long ranges (~5,000 rows, HTTP 200) | Download month by month, checking every month |
| Future intervals with load 0 | Incomplete days flagged and excluded |
| Daylight saving time (days with 46 and 50 half hours) | Daily mean, not sum; expected intervals from the time zone |
| Metering spikes (up to 15,672 MW in one half hour) | The corrected load is used; 2 days in 2016 with uncorrected spikes are excluded |
| MMGD: from 0.8 % (2019) to 12 % (2025) of load | No visible jump in 2019, but a growing drift (see Limitations) |

3,955 of the 3,957 days are valid.

## Architecture

```
ONS API ─┐
Open-Meteo ─┼─> Python (src/) ─> Neon (PostgreSQL) ─> SQL view v_daily_dataset ─> notebooks
IBGE / holidays ┘                                   └─> src/export_web.py ─> web/ (Vercel)
```

All analyses read from Neon. The tables store the original half-hourly load; the view
`v_daily_dataset` aggregates it by day, joins weather and calendar, and flags invalid days.

## Method

| Split | Dates | Use |
|---|---|---|
| Training | 2016–2022 | Fit models |
| Validation | 2023 | Choose thresholds and variables |
| 2024 | — | Separate analysis of the floods; then a final refit excluding the window 27 Apr → 30 Jun |
| **Test** | Jan 2025 → Oct 2026 | Final evaluation, **only once** |

- **Selection with validation:** degree-day thresholds (cold 12–18 °C, heat 15–22 °C) and extra variables
  added one at a time only if they lower validation RMSE by ≥ 1 %. Result: cold **12 °C**, heat **20 °C**,
  plus heat × time, month and year-end holidays.
- The configuration was frozen in [`results/selection_phase5.json`](results/selection_phase5.json) **before** reading the test,
  and the function that loads the data refuses to return the test set unless explicitly asked.
- **Two separate approaches:** *explain* (observed same-day temperature, no past load) and
  *forecast* (only information from the day before; the variant with the actual same-day temperature is an upper bound).
- HAC (Newey-West) standard errors because of residual autocorrelation.
- *Note:* the project was originally written in Spanish and translated to English after the evaluation. Only names and
  labels changed; the frozen selection keeps its original timestamp, and re-running every notebook gives identical figures.

## Results

Test metrics (source: [`results/metrics.csv`](results/metrics.csv)):

| Approach | Model | MAE (MW) | RMSE (MW) | R² |
|---|---|---|---|---|
| Baseline | B0 train mean | 784 | 1006 | −0.667 |
| Baseline | B1 weekday × month | 675 | 795 | −0.042 |
| Baseline | B2 naive (same as 7 days ago) | 358 | 490 | 0.604 |
| Explain | E1 T only (linear) | 762 | 921 | −0.398 |
| Explain | E2 T + T² only | 720 | 834 | −0.145 |
| Explain | E3 degree-days only (+ heat × time) | 601 | 678 | 0.243 |
| Explain | E4 calendar only | 303 | 456 | 0.658 |
| Explain | E5 calendar + degree-days | 286 | 381 | 0.760 |
| Explain | **E6 selected** | **242** | **303** | **0.849** |
| Forecast | P1 lags + calendar | 178 | 238 | 0.906 |
| Forecast | P2 + yesterday's temperature | 176 | 236 | 0.908 |
| Forecast | P3 + same-day temperature (perfect) | 184 | 234 | 0.910 |

On validation (2023), E6 had RMSE 192 MW and R² 0.924: **it gets worse on the test** (see Limitations).

![Test actual vs predicted](figures/fig06_test_actual_vs_predicted.png)

### The May 2024 floods

With a reference model fitted on 2016–2023 (a "no flood" counterfactual):

- Load fell by **14 to 16 %** for **2–3 weeks** (30 Apr → ~20 May), with a low of **−30 %
  on 5 May**. Between **220 and 310 GWh** were not consumed or not supplied (range depending on the level correction).
- About 20 % of the drop is lower estimated MMGD due to cloud cover, not lower consumption.
- There is no measurable persistent deficit after June 2024.
- Lost demand cannot be separated from supply outages.

![2024 floods](figures/fig05_floods_2024.png)

## Limitations

1. **The explanatory model loses its level over time.** On the test it underestimates load by **3.9 %** on average
   (174 MW; ~5.8 % in summer). About half is estimated MMGD growing faster than expected, and the other
   half is load excluding MMGD, which grew again in 2024–2025 after flat years. A linear trend does not anticipate it.
2. **"Load" mixes demand and an MMGD estimate** that the ONS adds since 2019; part of the trend is a metering effect.
3. **Autocorrelated residuals** (Durbin-Watson 0.46–0.87 for E6). With HAC errors, intervals are ~2 times wider,
   but the temperature effects remain clearly non-zero.
4. **Specification error found after the test:** a holiday on a Sunday subtracts both the Sunday effect and the
   holiday effect. It was not fixed, to avoid fitting the model to the test.
5. **Temperature as a proxy:** 4 population-weighted cities; no humidity, radiation or economic variables.
6. The cold threshold ended up on the edge of the grid (12 °C), although the error is almost the same between 12 and 18 °C.

**Future work** (would need validating with data after Oct 2026): apply the holiday effect only to weekdays,
model the load excluding MMGD and the MMGD separately, a more flexible trend or periodic refits, and cold and
heat slopes that change over time.

## Structure

```
rs-electricity-demand/
├── docs/phase1_exploration.md   # API exploration and data decisions
├── sql/                         # schema, views and predictions table
├── src/                         # ingestion, connection, features, chart style, web export
├── notebooks/
│   ├── 01_ingestion.ipynb             # download → Neon + quality checks
│   ├── 02_eda.ipynb                   # exploration (2016–2023 only)
│   ├── 03_floods.ipynb                # May 2024
│   ├── 04_models.ipynb                # selection, freeze and test
│   ├── 05_residuals.ipynb             # diagnostics
│   └── 06_regression_tutorial.ipynb   # tutorial: linear regression step by step (train/val only)
├── figures/                     # charts generated by the notebooks
├── results/                     # frozen selection and metrics
└── web/                         # static dashboard (HTML + JS) published on Vercel
```

## How to reproduce

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env            # and put your Neon DATABASE_URL in it
.venv/bin/python -m ipykernel install --user --name rs-electricity-demand
cd notebooks
for n in 01_ingestion 02_eda 03_floods 04_models 05_residuals 06_regression_tutorial; do
  ../.venv/bin/jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.timeout=1800 --ExecutePreprocessor.kernel_name=rs-electricity-demand $n.ipynb
done
```

The first run of `01_ingestion` downloads 130 months from the ONS (about 4 minutes) and caches them in `data/raw/`
(outside Git). Tested with Python 3.14. The ONS revises its series from time to time, so a later download
may change the figures slightly.

### Web dashboard

The page does not connect to Neon: it reads JSON files with already-computed results, so it needs no credentials.

```bash
.venv/bin/python -m src.export_web      # Neon + results/ → web/data/*.json
cd web && python3 -m http.server 8000   # view it locally: http://localhost:8000
```

Vercel publishes the `web/` folder (Root Directory `web`, preset *Other*, no build) on every push to `main`.
