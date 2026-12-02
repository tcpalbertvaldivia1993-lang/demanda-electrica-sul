"""Exporta los resultados ya calculados a JSON para el dashboard estático de web/.

La web no se conecta a Neon: solo lee estos archivos. Así no hace falta ninguna
credencial en el navegador ni en Vercel.

Fuentes (no se reajusta ningún modelo):
- resultados/*.csv y seleccion_fase5.json (notebooks 03 y 04)
- tablas predicciones y v_dataset_diario en Neon

Uso:  .venv/bin/python -m src.exportar_web
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy import text

from .config import PROJECT_ROOT
from .data import cargar_dataset, tipo_dia
from .db import get_engine

RESULTADOS = PROJECT_ROOT / "resultados"
SALIDA = PROJECT_ROOT / "web" / "data"

ESTACION = {12: "verano", 1: "verano", 2: "verano", 3: "otoño", 4: "otoño", 5: "otoño",
            6: "invierno", 7: "invierno", 8: "invierno", 9: "primavera", 10: "primavera", 11: "primavera"}
ORDEN_ESTACION = ["verano", "otoño", "invierno", "primavera"]
MODELOS_RESIDUOS = ["E6 seleccionado", "P1 rezagos + calendario"]


def _num(x, nd=1):
    """Número JSON redondeado; NaN -> None."""
    if x is None or (isinstance(x, float) and np.isnan(x)) or pd.isna(x):
        return None
    return round(float(x), nd)


def _lista(serie: pd.Series, nd=1) -> list:
    return [_num(v, nd) for v in serie]


def _guardar(nombre: str, datos) -> None:
    ruta = SALIDA / nombre
    ruta.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  {nombre}: {ruta.stat().st_size / 1024:.0f} KB")


def exportar_resumen() -> None:
    met = pd.read_csv(RESULTADOS / "metricas.csv")
    efecto = pd.read_csv(RESULTADOS / "efecto_temperatura.csv")
    sel = json.loads((RESULTADOS / "seleccion_fase5.json").read_text(encoding="utf-8"))
    inund = pd.read_csv(RESULTADOS / "inundaciones_2024_resumen.csv")

    metricas = [{
        "etapa": r.etapa, "enfoque": r.enfoque, "modelo": r.modelo, "conjunto": r.conjunto,
        "MAE": _num(r.MAE, 1), "RMSE": _num(r.RMSE, 1), "R2": _num(r.R2, 4), "n": int(r.n),
    } for r in met.itertuples()]

    efectos = [{
        "sin": r["sin temperatura"], "con": r["con temperatura"],
        "rmse_sin": _num(r["RMSE sin"]), "rmse_con": _num(r["RMSE con"]),
        "reduccion_pct": _num(r["reducción RMSE %"], 2),
        "r2_sin": _num(r["R² sin"], 4), "r2_con": _num(r["R² con"], 4),
    } for _, r in efecto.iterrows()]

    inundaciones = [{
        "version": r["version"], "ajuste_pct": _num(r["ajuste_%"]), "inicio": r["inicio"],
        "ultimo_dia": r["ultimo_dia_afectado"], "dias": int(r["dias"]),
        "caida_media_pct": _num(r["caida_media_%"]), "caida_media_mw": _num(r["caida_media_MW"], 0),
        "peor_dia": r["peor_dia"], "peor_dia_pct": _num(r["peor_dia_%"]),
        "energia_gwh": _num(r["energia_GWh"], 0),
    } for _, r in inund.iterrows()]

    _guardar("resumen.json", {
        "generado": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seleccion": {
            "congelado_en": sel["congelado_en"],
            "base_frio": sel["opciones_explicar"]["base_frio"],
            "base_calor": sel["opciones_explicar"]["base_calor"],
            "extras": sel["extras_elegidas"],
            "test": sel["test"],
            "ajuste_final": sel["ajuste_final"],
            "formulas": sel["formulas"],
        },
        "metricas": metricas,
        "efecto_temperatura": efectos,
        "inundaciones": inundaciones,
    })


def exportar_series(engine) -> pd.DataFrame:
    # El test ya se evaluó (Fase 5); aquí solo se lee para mostrarlo.
    ds = cargar_dataset(engine, ("train", "val", "inundaciones", "test"), permitir_test=True)
    ds["tipo"] = tipo_dia(ds)
    pred = pd.read_sql(text("SELECT modelo, fecha, conjunto, real_mw, pred_mw FROM predicciones "
                            "WHERE etapa = 'final'"), engine, parse_dates=["fecha"])

    conj = (pred.drop_duplicates("fecha").set_index("fecha")["conjunto"])
    ancho = pred.pivot(index="fecha", columns="modelo", values="pred_mw")
    df = ds.set_index("fecha").join(ancho).join(conj.rename("conjunto_final"))
    df["conjunto_final"] = df["conjunto_final"].fillna("excluido")   # ventana de inundación y días sin rezagos

    modelos = list(ancho.columns)
    _guardar("series.json", {
        "fecha": [d.strftime("%Y-%m-%d") for d in df.index],
        "conjunto": list(df["conjunto_final"]),
        "tipo": list(df["tipo"]),
        "real": _lista(df["carga_mwmed"]),
        "mmgd": _lista(df["mmgd_mwmed"]),
        "temp": _lista(df["temp_media_pond"], 2),
        "pred": {m: _lista(df[m]) for m in modelos},
    })
    return pred.merge(ds[["fecha", "mes", "dia_semana", "es_feriado", "es_facultativo", "nombre_feriado",
                          "temp_media_pond"]], on="fecha", how="left")


def exportar_residuos(r: pd.DataFrame) -> None:
    r = r[r.modelo.isin(MODELOS_RESIDUOS)].copy()
    r["res"] = r.real_mw - r.pred_mw
    r["res_pct"] = 100 * r.res / r.pred_mw
    r["estacion"] = r.mes.map(ESTACION)

    def agregar(g):
        return pd.Series({"sesgo_pct": g.res_pct.mean(), "MAE": g.res.abs().mean(),
                          "RMSE": np.sqrt((g.res ** 2).mean()), "dias": len(g)})

    est = r.groupby(["modelo", "conjunto", "estacion"]).apply(agregar, include_groups=False).reset_index()
    por_estacion = [{"modelo": x.modelo, "conjunto": x.conjunto, "estacion": x.estacion,
                     "sesgo_pct": _num(x.sesgo_pct), "MAE": _num(x.MAE), "RMSE": _num(x.RMSE),
                     "dias": int(x.dias)} for x in est.itertuples()]

    e6 = r[r.modelo == "E6 seleccionado"].copy()
    nombres = {1: "lun", 2: "mar", 3: "mié", 4: "jue", 5: "vie", 6: "sáb", 7: "dom"}
    e6["tipo"] = np.where(e6.es_feriado, "feriado",
                          np.where(e6.es_facultativo, "facultativo", e6.dia_semana.map(nombres)))
    td = e6.groupby(["tipo", "conjunto"])["res_pct"].agg(["mean", "std", "count"]).reset_index()
    por_tipo = [{"tipo": x.tipo, "conjunto": x.conjunto, "sesgo_pct": _num(x.mean),
                 "desv_pct": _num(x.std), "dias": int(x.count)} for x in td.itertuples()]

    peores = e6[e6.conjunto == "test"].assign(a=lambda z: z.res.abs()).nlargest(15, "a")
    peores_dias = [{"fecha": x.fecha.strftime("%Y-%m-%d"), "real": _num(x.real_mw, 0), "pred": _num(x.pred_mw, 0),
                    "res_pct": _num(x.res_pct), "temp": _num(x.temp_media_pond), "tipo": x.tipo,
                    "feriado": x.nombre_feriado if isinstance(x.nombre_feriado, str) else None}
                   for x in peores.itertuples()]

    _guardar("residuos.json", {"estaciones": ORDEN_ESTACION, "por_estacion": por_estacion,
                               "por_tipo": por_tipo, "peores_test_e6": peores_dias})


def exportar_inundaciones() -> None:
    d = pd.read_csv(RESULTADOS / "inundaciones_2024_diario.csv")
    res = pd.read_csv(RESULTADOS / "inundaciones_2024_resumen.csv").set_index("version")
    _guardar("inundaciones.json", {
        "version": "mediana ene–abr",
        "banda7_pct": _num(res.loc["mediana ene–abr", "banda7_%"], 2),
        "fecha": list(d.fecha),
        "real": _lista(d.carga_mwmed),
        "esperada": _lista(d.esperada_aj),
        "efecto_pct": _lista(d["efecto_%"], 2),
        "efecto_7d_pct": _lista(d["efecto_7d_%"], 2),
        "en_ventana": [bool(v) for v in d.en_ventana],
    })


def main() -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    engine = get_engine()
    print("Exportando a web/data/:")
    exportar_resumen()
    r = exportar_series(engine)
    exportar_residuos(r)
    exportar_inundaciones()


if __name__ == "__main__":
    main()
