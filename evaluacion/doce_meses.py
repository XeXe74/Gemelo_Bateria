"""Evaluación de 12 meses (OBJ-01 a OBJ-04, REQ-0170, REQ-0380 y REQ-0390; DEC-31).

Simula los 10 años de uso (semillas 0-9) con cinco estrategias sobre los mismos días y la misma batería:
siempre 100 %, siempre 80 %, la carga optimizada de iOS, el gemelo (riesgo de 1 incidente cada 90 días) y el
oráculo. Además, dos análisis de sensibilidad con el gemelo: el riesgo aceptado (30 y 365 días) y la velocidad de
degradación por ciclado de la batería real (±30 %), que el gemelo no conoce.

Uso (desde la carpeta Gemelo_Bateria): .venv/Scripts/python -m evaluacion.doce_meses
Guarda data/evaluacion/resultados.csv y data/evaluacion/resumen.md.
"""
from __future__ import annotations

import os
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from .comun import ESTRATEGIAS, NOMBRES, dias_hasta_80, ejecutar, euros_por_punto

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = RAIZ / "data" / "evaluacion"
SEMILLAS = range(10)
INICIO = date(2026, 11, 16)
MES = 30.44  # días


def trabajos() -> list[dict]:
    t = [{"semilla": s, "estrategia": e, "etiqueta": "base"} for s in SEMILLAS for e in ESTRATEGIAS]
    t += [{"semilla": s, "estrategia": "gemelo", "riesgo": r, "etiqueta": f"riesgo {r}"}
          for s in SEMILLAS for r in (30, 365)]
    t += [{"semilla": s, "estrategia": e, "factor_ciclado": f, "etiqueta": f"ciclado x{f}"}
          for s in SEMILLAS for e in ("100", "gemelo") for f in (0.7, 1.3)]
    return t


def _uno(t: dict) -> dict:
    return ejecutar(t["semilla"], t["estrategia"], t.get("riesgo", 90), t.get("factor_ciclado"), etiqueta=t["etiqueta"])


def fecha(dias: float) -> str:
    return (INICIO + timedelta(days=float(dias))).strftime("%d/%m/%Y") if np.isfinite(dias) else "nunca"


def tabla(df: pd.DataFrame) -> str:
    """Tabla en Markdown sin dependencias externas."""
    cab = "| " + " | ".join(df.columns) + " |\n|" + "---|" * len(df.columns) + "\n"
    return cab + "\n".join("| " + " | ".join(str(v) for v in fila) + " |" for fila in df.itertuples(index=False))


def resumen(res: list[dict]) -> str:
    df = pd.DataFrame([r["fila"] for r in res])
    eur = euros_por_punto()
    base = df[df["etiqueta"] == "base"]
    ref = base[base["estrategia"] == "100"].set_index("semilla")
    out = [f"# Evaluación de 12 meses ({date.today():%d/%m/%Y})", "",
           "Diez años de uso (semillas 0-9), la misma batería (semilla de la unidad 1234) y riesgo de 1 incidente "
           "cada 90 días. La llegada al 80 % se extrapola repitiendo el año con la batería real del simulador.", ""]

    filas = []
    for e in ESTRATEGIAS:
        x = base[base["estrategia"] == e].set_index("semilla")
        ganados = (x["dias_hasta_80"] - ref["dias_hasta_80"]) / MES
        filas.append({"Estrategia": NOMBRES[e], "Incidentes/año": f"{x['incidentes'].mean():.1f}",
                      "Salud final (%)": f"{x['salud_final'].mean():.2f}",
                      "Pérdida (puntos/año)": f"{x['perdida_puntos'].mean():.2f}",
                      "Llega al 80 % (mediana)": fecha(x["dias_hasta_80"].median()),
                      "Meses ganados (media, mín.-máx.)": f"{ganados.mean():.1f} ({ganados.min():.1f}-{ganados.max():.1f})",
                      "€/año ahorrados": f"{(x['salud_final'] - ref['salud_final']).mean() * eur:.2f}"})
    out += ["## Resultados por estrategia", "", tabla(pd.DataFrame(filas)), ""]

    g = base[base["estrategia"] == "gemelo"].set_index("semilla")
    o = base[base["estrategia"] == "oraculo"].set_index("semilla")
    dif = g["incidentes"] - ref["incidentes"]
    retrasa = g["dias_hasta_80"] > ref["dias_hasta_80"]
    out += ["## Requisitos", "",
            f"- REQ-0380: el gemelo añade de media {dif.mean():.1f} incidentes al año respecto a siempre 100 % "
            f"(máximo permitido {365 / 90:.1f}; por año: {', '.join(str(int(v)) for v in dif)}). "
            f"{'CUMPLE' if dif.mean() <= 365 / 90 else 'NO CUMPLE'}.",
            f"- REQ-0390: el gemelo retrasa la llegada al 80 % en {int(retrasa.sum())} de 10 años. "
            f"{'CUMPLE' if retrasa.all() else 'NO CUMPLE'}.",
            f"- Fracción del margen del oráculo que consigue el gemelo: "
            f"{((g['dias_hasta_80'] - ref['dias_hasta_80']) / (o['dias_hasta_80'] - ref['dias_hasta_80'])).mean():.0%}.",
            f"- Decisiones dudosas del gemelo (se aplica el límite seguro): {g['decisiones_dudosas'].mean():.0f} al año. "
            f"Noches en las que ni el 100 % evita el incidente (oráculo): {o['noches_inevitables'].mean():.1f} al año.", ""]

    filas = []
    for e in ESTRATEGIAS:
        x = base[base["estrategia"] == e]
        filas.append({"Estrategia": NOMBRES[e], "Incidentes en días con imprevisto": int(x["incidentes_dia_con_imprevisto"].sum()),
                      "Incidentes en total": int(x["incidentes"].sum()),
                      "Porcentaje": f"{x['incidentes_dia_con_imprevisto'].sum() / max(1, x['incidentes'].sum()):.0%}"})
    out += ["## Imprevistos (10 años)", "",
            f"Días con algún imprevisto: {base[base['estrategia'] == '100']['dias_con_imprevisto'].mean():.0f} al año.",
            "", tabla(pd.DataFrame(filas)), ""]

    filas = []
    for etiqueta, riesgo in (("riesgo 30", 30), ("base", 90), ("riesgo 365", 365)):
        x = df[(df["etiqueta"] == etiqueta) & (df["estrategia"] == "gemelo")].set_index("semilla")
        ganados = (x["dias_hasta_80"] - ref["dias_hasta_80"]) / MES
        filas.append({"Riesgo aceptado": f"1 cada {riesgo} días", "Incidentes/año": f"{x['incidentes'].mean():.1f}",
                      "Más que siempre 100 %": f"{(x['incidentes'] - ref['incidentes']).mean():.1f}",
                      "Noches al 80 %": f"{x['noches_80'].mean():.0f}", "Noches al 100 %": f"{x['noches_100'].mean():.0f}",
                      "Meses ganados": f"{ganados.mean():.1f}"})
    out += ["## Sensibilidad al riesgo aceptado", "", tabla(pd.DataFrame(filas)), ""]

    filas = []
    for f in (0.7, 1.0, 1.3):
        sel = df["factor_ciclado"] == f
        sel &= (df["etiqueta"] == "base") if f == 1.0 else True
        x100 = df[sel & (df["estrategia"] == "100")].set_index("semilla")
        xg = df[sel & (df["estrategia"] == "gemelo")].set_index("semilla")
        ganados = (xg["dias_hasta_80"] - x100["dias_hasta_80"]) / MES
        filas.append({"Ciclado de la batería real": f"x{f}", "Siempre 100 %: llega al 80 %": fecha(x100["dias_hasta_80"].median()),
                      "Gemelo: llega al 80 %": fecha(xg["dias_hasta_80"].median()), "Meses ganados": f"{ganados.mean():.1f}",
                      "Retrasa en todos los años": "sí" if (ganados > 0).all() else "no"})
    out += ["## Sensibilidad a la degradación por ciclado", "", tabla(pd.DataFrame(filas)), ""]

    # REQ-0170: fechas que estima MOD-002 al final del año frente a la extrapolación con la batería real
    por_clave = {(r["fila"]["etiqueta"], r["fila"]["semilla"], r["fila"]["estrategia"]): r for r in res}
    filas, errores, dentro = [], [], []
    for s in SEMILLAS:
        rg, r100 = por_clave[("base", s, "gemelo")], por_clave[("base", s, "100")]
        fg = rg["fila"]
        real_obs = fg["dias_hasta_80"] - fg["dias_simulados"]
        real_100 = dias_hasta_80(rg["bateria"], r100["niveles"], r100["temps"])
        for nombre, est, inf, sup, real in (
                ("con la estrategia del gemelo", fg["mod002_dias_80"], fg["mod002_dias_80_inf"], fg["mod002_dias_80_sup"], real_obs),
                ("siempre al 100 %", fg["mod002_dias_80_con_100"], fg["mod002_dias_80_con_100_inf"],
                 fg["mod002_dias_80_con_100_sup"], real_100)):
            errores.append(abs(est - real) / real)
            dentro.append(inf <= real <= sup)
            filas.append({"Año": f"s{s}", "Proyección": nombre, "MOD-002 (días)": f"{est:.0f} ({inf:.0f}-{sup:.0f})",
                          "Real (días)": f"{real:.0f}", "Error": f"{(est - real) / real:+.0%}"})
    out += ["## REQ-0170: llegada al 80 % estimada por el modelo de degradación al final del año", "",
            f"Error relativo medio {np.mean(errores):.0%}; la llegada real cae dentro del intervalo del 90 % en "
            f"{sum(dentro)} de {len(dentro)} proyecciones.", "", tabla(pd.DataFrame(filas)), ""]

    t = df["segundos"]
    out += [f"Tiempo de simulación por año: gemelo {df[df['estrategia'] == 'gemelo']['segundos'].mean():.0f} s de media "
            f"(máximo {df[df['estrategia'] == 'gemelo']['segundos'].max():.0f} s); total {t.sum() / 60:.0f} min de cálculo.", ""]
    return "\n".join(out), df


def main() -> None:
    CARPETA.mkdir(parents=True, exist_ok=True)
    lista = trabajos()
    # Un hilo de cálculo por proceso, para que los procesos en paralelo no compitan entre sí
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[var] = "1"
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 2)) as ex:
        res = list(ex.map(_uno, lista))
    texto, df = resumen(res)
    df.to_csv(CARPETA / "resultados.csv", index=False, encoding="utf-8")
    (CARPETA / "resumen.md").write_text(texto, encoding="utf-8", newline="\n")
    # Perfil diario de cada estrategia en el año principal, para las figuras del informe
    diarios = [r["dias"].assign(estrategia=r["fila"]["estrategia"]) for r in res
               if r["fila"]["etiqueta"] == "base" and r["fila"]["semilla"] == 0]
    pd.concat(diarios).to_csv(CARPETA / "diario_s0.csv", index=False, encoding="utf-8")
    print(texto)
    print(f"{len(lista)} simulaciones en {(time.perf_counter() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
