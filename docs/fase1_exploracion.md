# Fase 1: Exploración de las fuentes

Fecha de exploración: 2026-11-28. No se cargó nada en Neon.

## 1. ONS: API de carga verificada (área RS)

- **Endpoint:** `GET https://apicarga.ons.org.br/prd/cargaverificada?dat_inicio=AAAA-MM-DD&dat_fim=AAAA-MM-DD&cod_areacarga=RS`
- **Resolución:** semihoraria, 48 filas por día normal.
- **Columnas:** `cod_areacarga`, `din_atualizacao`, `dat_referencia`, `din_referenciautc`, `val_cargaglobal`, `val_cargaglobalcons`, `val_cargaglobalsmmgd`, `val_cargasupervisionada`, `val_carganaosupervisionada`, `val_cargammgd`, `val_consistencia`.
- **Histórico:** datos continuos desde el **2016-01-01**. Entre 2000 y 2015 no hay nada, salvo un día suelto (2010-01-01) que se descarta.
- **Último dato:** el día actual. Pero las medias horas que todavía no han ocurrido vienen con **`val_cargaglobal = 0.0`**.

### Problemas encontrados y cómo se resolverán

| Problema | Evidencia | Qué haré en la Fase 2 |
|---|---|---|
| **JSON inválido** | Hasta feb-2019 los campos de MMGD vienen vacíos (`"val_cargammgd": ,`) | Antes de leer, cambiar `: ,` por `: null,` |
| **Truncamiento silencioso** | Al pedir un año completo llegan HTTP 200 y solo 105 días (~5.000 filas). Al pedir dos años, 104 días | Descargar **mes a mes** y comprobar que llegan todos los días del mes |
| **Días incompletos con ceros** | Hoy: 48 filas, pero la tarde con `0.0` | Contar los intervalos con carga > 0. Marcar y excluir los días incompletos |
| **Zona horaria / horario de verano** | `din_referenciautc` está en UTC y `dat_referencia` es la fecha **local**. El 4-nov-2018 tiene 46 filas y el 16-feb-2019 tiene 50 | Agregar por `dat_referencia` con la **media** de MW (carga media, MWmed), no con la suma. Así los días de 23 h o 25 h no salen sesgados. El "número esperado de intervalos" se calcula con `America/Sao_Paulo` |
| **Revisiones del ONS** | `din_atualizacao` va de 2020 a 2026: la serie se reprocesó (por ejemplo, 2023 en adelante el 14-ago-2026) | Guardar `din_atualizacao` en Neon y anotar la fecha de descarga |

### MMGD (micro y minigeneración distribuida)

- Hasta el **2019-02-16** los campos de MMGD vienen vacíos. A partir del **2019-02-17** tienen valor.
- Se cumple `val_cargaglobal = val_cargaglobalsmmgd + val_cargammgd`. Es decir, desde esa fecha la "carga global" **incluye** una estimación de la MMGD.
- Crece mucho. Promedio del día 15 de cada mes:

| Fecha | Carga global | MMGD | % |
|---|---|---|---|
| 2019-07-15 | 3.863 MW | 17 MW | 0,4 % |
| 2022-01-15 | 5.154 MW | 266 MW | 5 % |
| 2024-01-15 | 5.318 MW | 662 MW | 12 % |
| 2026-01-15 | 6.521 MW | 977 MW | 15 % |

- **Consecuencia:** la serie tiene un **cambio de medición el 17-feb-2019**. El salto es pequeño ese día, pero la diferencia crece con los años. La carga "sin MMGD" (lo que ve la red) además depende de la radiación solar, que está correlacionada con la temperatura.

## 2. Open-Meteo Archive (ciudades de RS)

- `https://archive-api.open-meteo.com/v1/archive`, `daily=temperature_2m_mean,max,min`, `timezone=America/Sao_Paulo`.
- Una sola petición por ciudad devuelve 2016–2026 completo (3.985 días, sin nulos).

| Ciudad | Altitud | T media 2016–2026 |
|---|---|---|
| Porto Alegre | 15 m | 19,9 °C |
| Caxias do Sul | 783 m | 16,5 °C |
| Pelotas | 10 m | 18,6 °C |
| Santa Maria | 154 m | 19,4 °C |

- **Ojo:** devuelve datos hasta *hoy*. Los últimos días probablemente salen de modelos o pronósticos que se corrigen después. Por eso se corta al último mes completo.
- Caxias do Sul está 3 °C más fría por la altitud. Ponderar por población mezcla climas distintos. La elección entre "solo Porto Alegre" y "4 ciudades ponderadas" se decidirá **con la validación**, nunca con el test. Las poblaciones se tomarán del Censo IBGE 2022 en la Fase 2.

## 3. Propuesta final de período y división por fechas

Los datos empiezan en 2016, no en 2015 como suponía el plan.

| Conjunto | Fechas | Uso |
|---|---|---|
| Entrenamiento | 2016-01-01 → 2022-12-31 | Ajustar los modelos |
| Validación | 2023-01-01 → 2023-12-31 | Elegir variables, umbrales CDD/HDD y ciudades |
| Inundaciones (aparte) | 2024-01-01 → 2024-12-31 | Fase 4. No entra en la validación ni en el test |
| Test final | 2025-01-01 → 2026-10-31 | Se evalúa una sola vez, con train+validación reajustados |

Para marcar con variables indicadoras: COVID (mar–jun 2020) y el cambio de MMGD (desde el 17-feb-2019).

## 4. Decisión pendiente: qué carga usar como objetivo

- **A) `val_cargaglobal` (recomendada):** la demanda total, incluida la MMGD estimada. Es lo más cercano a "la demanda" que pregunta el proyecto. Inconveniente: desde 2019 incluye una *estimación* y antes no. Antes de 2019 la MMGD era muy pequeña (menos del 0,5 %), así que el sesgo es pequeño.
- **B) `val_cargaglobalsmmgd`:** la carga que ve la red. Solo existe desde el 17-feb-2019 (y antes coincide con la global), y mezcla el efecto del sol.
- En los dos casos se revisará en el EDA si hay un salto en feb-2019 y se probará con validación una variable indicadora para la MMGD.

**Decisión (2026-11-30):** opción A. En la Fase 2 se precisó que la variable es
`val_cargaglobalcons`, la carga global *consistida*: es `val_cargaglobal + val_consistencia`.
Es el mismo concepto (demanda total con MMGD), pero con las correcciones del ONS aplicadas.
La carga bruta tiene picos de medición (hasta 15.672 MW) que la consistida corrige.
`val_consistencia` está en MW: no es un indicador 0/1.
