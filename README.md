# ¿Cuánto ayuda la temperatura a explicar la demanda eléctrica diaria en Rio Grande do Sul?

Proyecto de portafolio con regresión lineal, Python, SQL (Neon/PostgreSQL) y datos abiertos del
ONS (operador del sistema eléctrico brasileño) y de Open-Meteo.

**Dashboard interactivo:** https://demanda-electrica-sul.vercel.app

## Respuesta corta

En el **test** (ene-2025 → oct-2026, 669 días, nunca usados para elegir nada):

| Objetivo | Sin temperatura | Con temperatura | Mejora |
|---|---|---|---|
| **Explicar** la carga diaria (mismo calendario) | RMSE 456 MW · R² 0,66 | RMSE **303 MW** · R² **0,85** | **−33 % de error** |
| **Pronosticar** sabiendo la carga de ayer | RMSE 238 MW · R² 0,906 | 236 MW (temperatura de ayer) · 234 MW (temperatura del día, "perfecta") | −0,8 % / −1,7 % |

- **Para explicar la demanda, la temperatura ayuda mucho.** Para pronosticar a un día vista aporta muy poco,
  porque la carga de ayer ya contiene el efecto del clima.
- **La relación no es lineal:** entre 12 y 20 °C la temperatura no cambia la carga; por encima de 20 °C cada °C
  suma unos **208 MW** (a finales de 2025), y esa sensibilidad **crece unos 10,6 MW/°C por año**; por debajo de 12 °C
  cada °C suma unos 62 MW.
- **La temperatura sola no basta** (R² entre −0,40 y 0,24 en test): sin calendario ni tendencia no supera a la media.

![Temperatura vs carga](figures/fig02_temperatura_vs_carga.png)

## Datos

| Fuente | Qué | Detalle |
|---|---|---|
| [ONS – API de carga verificada](https://apicarga.ons.org.br/prd/cargaverificada) | Carga del área **RS**, cada 30 min | 2016-01-01 → 2026-10-31 · 189.938 intervalos |
| [Open-Meteo Archive](https://open-meteo.com/en/docs/historical-weather-api) | Temperatura diaria media/máx/mín | Porto Alegre, Caxias do Sul, Pelotas, Santa Maria |
| IBGE, Censo 2022 (tabla 4709) | Población de cada ciudad | Pesos de la temperatura media ponderada |
| Librería `holidays` | Feriados nacionales, de RS y facultativos | 190 registros |

**Variable objetivo:** media diaria de `val_cargaglobalcons` (carga global *consistida* por el ONS, en MW medios).
Incluye la micro y minigeneración distribuida (MMGD) estimada desde el 17-feb-2019.

### Problemas de datos encontrados (y cómo se trataron)

| Problema | Tratamiento |
|---|---|
| JSON inválido antes de 2019 (campos de MMGD vacíos) | Se corrigen a `null` antes de leer |
| Truncamiento silencioso en rangos largos (~5.000 filas, HTTP 200) | Descarga mes a mes, comprobando cada mes |
| Intervalos futuros con carga 0 | Días incompletos marcados y excluidos |
| Horario de verano (días de 46 y 50 medias horas) | Media diaria, no suma; intervalos esperados según la zona horaria |
| Picos de medición (hasta 15.672 MW en una media hora) | Se usa la carga consistida; 2 días de 2016 con picos sin corregir se excluyen |
| MMGD: del 0,8 % (2019) al 12 % (2025) de la carga | Sin salto visible en 2019, pero sí una deriva creciente (ver Limitaciones) |

3.955 de los 3.957 días son válidos.

## Arquitectura

```
ONS API ─┐
Open-Meteo ─┼─> Python (src/) ─> Neon (PostgreSQL) ─> vista SQL v_dataset_diario ─> notebooks
IBGE / holidays ┘
```

Todos los análisis leen de Neon. Las tablas guardan la carga semihoraria original; la vista
`v_dataset_diario` la agrega por día, une el clima y el calendario y marca los días no válidos.

## Método

| Conjunto | Fechas | Uso |
|---|---|---|
| Entrenamiento | 2016–2022 | Ajustar modelos |
| Validación | 2023 | Elegir umbrales y variables |
| 2024 | — | Análisis aparte de las inundaciones; después, reajuste final sin la ventana 27-abr → 30-jun |
| **Test** | ene-2025 → oct-2026 | Evaluación final, **una sola vez** |

- **Selección con validación:** umbrales de grados-día (frío 12–18 °C, calor 15–22 °C) y variables extra
  añadidas de una en una solo si bajan el RMSE de validación ≥ 1 %. Resultado: frío **12 °C**, calor **20 °C**,
  más calor × tiempo, mes y vacaciones de fin de año.
- La configuración se congeló en [`resultados/seleccion_fase5.json`](resultados/seleccion_fase5.json) **antes** de leer el test,
  y la función que carga los datos se niega a devolver el test si no se pide explícitamente.
- **Dos enfoques separados:** *explicar* (temperatura observada del mismo día, sin carga pasada) y
  *pronosticar* (solo información del día anterior; la variante con la temperatura real del día es un límite superior).
- Errores estándar HAC (Newey-West) por la autocorrelación de los residuos.

## Resultados

Métricas en test (fuente: [`resultados/metricas.csv`](resultados/metricas.csv)):

| Enfoque | Modelo | MAE (MW) | RMSE (MW) | R² |
|---|---|---|---|---|
| Baseline | B0 media del train | 784 | 1006 | −0,667 |
| Baseline | B1 día de la semana × mes | 675 | 795 | −0,042 |
| Baseline | B2 ingenuo (igual que hace 7 días) | 358 | 490 | 0,604 |
| Explicar | E1 solo T (lineal) | 762 | 921 | −0,398 |
| Explicar | E2 solo T + T² | 720 | 834 | −0,145 |
| Explicar | E3 solo grados-día (+ calor × tiempo) | 601 | 678 | 0,243 |
| Explicar | E4 solo calendario | 303 | 456 | 0,658 |
| Explicar | E5 calendario + grados-día | 286 | 381 | 0,760 |
| Explicar | **E6 seleccionado** | **242** | **303** | **0,849** |
| Pronosticar | P1 rezagos + calendario | 178 | 238 | 0,906 |
| Pronosticar | P2 + temperatura de ayer | 176 | 236 | 0,908 |
| Pronosticar | P3 + temperatura del día (perfecta) | 184 | 234 | 0,910 |

En validación (2023), E6 tenía RMSE 192 MW y R² 0,924: **empeora en el test** (ver Limitaciones).

![Test real vs predicho](figures/fig06_test_real_vs_predicho.png)

### Inundaciones de mayo de 2024

Con un modelo de referencia ajustado en 2016–2023 (contrafactual "sin inundación"):

- La carga cayó entre un **14 y un 16 %** durante **2–3 semanas** (30-abr → ~20-may), con un mínimo del **−30 %
  el 5 de mayo**. Entre **220 y 310 GWh** no se consumieron o no se suministraron (rango según la corrección de nivel).
- Cerca del 20 % de la caída es MMGD estimada más baja por la nubosidad, no menos consumo.
- No hay un déficit persistente medible después de junio de 2024.
- No se puede separar la demanda perdida de los cortes de suministro.

![Inundaciones 2024](figures/fig05_inundaciones_2024.png)

## Limitaciones

1. **El modelo explicativo pierde nivel con el tiempo.** En el test subestima la carga un **3,9 %** de media
   (174 MW; ~5,8 % en verano). Cerca de la mitad es MMGD estimada que crece más deprisa de lo previsto, y la otra
   mitad es la carga sin MMGD, que volvió a crecer en 2024–2025 tras años planos. Una tendencia lineal no lo anticipa.
2. **La "carga" mezcla demanda y una estimación de MMGD** que el ONS suma desde 2019; parte de la tendencia es un efecto de medición.
3. **Residuos autocorrelacionados** (Durbin-Watson 0,46–0,87 en E6). Con errores HAC, los intervalos son ~2 veces más anchos,
   pero los efectos de la temperatura siguen siendo claramente distintos de cero.
4. **Error de especificación encontrado después del test:** un feriado en domingo resta a la vez el efecto domingo y el
   efecto feriado. No se corrigió para no ajustar el modelo al test.
5. **Temperatura como proxy:** 4 ciudades ponderadas por población; sin humedad, radiación ni variables económicas.
6. El umbral de frío quedó en el borde de la rejilla (12 °C), aunque el error es casi igual entre 12 y 18 °C.

**Trabajo futuro** (habría que validarlo con datos posteriores a oct-2026): aplicar el efecto feriado solo a días laborables,
modelar por separado la carga sin MMGD y la MMGD, una tendencia más flexible o reajustes periódicos, y pendientes de frío y
calor que cambien con el tiempo.

## Estructura

```
demanda-electrica-sul/
├── docs/fase1_exploracion.md   # exploración de las APIs y decisiones de datos
├── sql/                        # esquema, vistas y tabla de predicciones
├── src/                        # ingesta, conexión, variables, estilo de gráficos
├── notebooks/
│   ├── 01_ingesta.ipynb        # descarga → Neon + controles de calidad
│   ├── 02_eda.ipynb            # exploración (solo 2016–2023)
│   ├── 03_inundaciones.ipynb   # mayo 2024
│   ├── 04_modelos.ipynb        # selección, congelado y test
│   └── 05_residuos.ipynb       # diagnóstico
├── figures/                    # gráficos generados por los notebooks
├── resultados/                 # selección congelada y métricas
└── web/                        # dashboard estático (HTML + JS) publicado en Vercel
```

## Cómo reproducirlo

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env            # y pon tu DATABASE_URL de Neon
.venv/bin/python -m ipykernel install --user --name demanda-electrica-sul
cd notebooks
for n in 01_ingesta 02_eda 03_inundaciones 04_modelos 05_residuos; do
  ../.venv/bin/jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.timeout=1800 --ExecutePreprocessor.kernel_name=demanda-electrica-sul $n.ipynb
done
```

La primera ejecución de `01_ingesta` descarga 130 meses del ONS (unos 4 minutos) y los guarda en `data/raw/`
(fuera de Git). Probado con Python 3.14. El ONS revisa sus series de vez en cuando: una descarga posterior
puede cambiar ligeramente las cifras.

### Dashboard web

La web no se conecta a Neon: lee archivos JSON con los resultados ya calculados, así que no necesita credenciales.

```bash
.venv/bin/python -m src.exportar_web   # Neon + resultados/ → web/data/*.json
cd web && python3 -m http.server 8000  # verla en local: http://localhost:8000
```

Vercel publica la carpeta `web/` (Root Directory `web`, preset *Other*, sin build) en cada push a `main`.
