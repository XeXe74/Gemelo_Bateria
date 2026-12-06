"""Piezas comunes de la evaluación: el oráculo, la llegada real al 80 % y la ejecución de una estrategia en un año.

El oráculo (DEC-31) es un gemelo «perfecto» que sirve de techo: cada noche prueba los límites de menor a mayor
sobre una copia del activo, que conoce el día de mañana real con sus imprevistos, y se queda con el primero que no
da un incidente. Si ninguno lo evita, aplica el 100 %.

La llegada al 80 % no ocurre dentro del año en ninguna estrategia, así que se extrapola con la batería «real» del
simulador: se repite el mismo año de uso, con los niveles y las temperaturas que tuvo con esa estrategia, hasta que
la salud baja del 80 % (DEC-31). Así se respeta la forma de la degradación por calendario, que se frena con el
tiempo, en lugar de prolongar una recta.
"""
from __future__ import annotations

import copy
import time

import numpy as np

from gemelo import maqueta
from gemelo.decision import LIMITES
from gemelo.politica import GemeloPorLotes
from sim.generar_uso import DatosUso, leer_uso, ruta_uso
from sim.rutina import PASO
from sim.simulador import politica_fija, politica_optimizada, simular

DT_DIAS = PASO.total_seconds() / 86400
ESTRATEGIAS = ("100", "80", "optimizada", "gemelo", "oraculo")
NOMBRES = {"100": "Siempre 100 %", "80": "Siempre 80 %", "optimizada": "Carga optimizada de iOS",
           "gemelo": "Gemelo", "oraculo": "Oráculo"}
SEMILLA_UNIDAD = 1234  # la batería del iPhone del usuario: la misma unidad en todos los años de uso


class Oraculo:
    """Elige el límite más bajo que no da un incidente al día siguiente, conociendo ese día de antemano."""

    def __init__(self):
        self.act = None
        self.registro: list[dict] = []

    def conocer(self, act) -> None:
        self.act = act

    def __call__(self, ctx) -> int:
        for limite in LIMITES:
            if not self._incidente(limite):
                self.registro.append({"dia": ctx.manana, "limite": limite, "evitable": True})
                return limite
        self.registro.append({"dia": ctx.manana, "limite": max(LIMITES), "evitable": False})
        return max(LIMITES)

    def _incidente(self, limite: int) -> bool:
        """Simula sobre una copia del activo hasta la siguiente conexión nocturna."""
        a = copy.copy(self.act)
        a.bat = copy.deepcopy(self.act.bat)
        a.rng_unidad = copy.deepcopy(self.act.rng_unidad)  # el ruido de la salud de Ajustes no debe avanzar
        a.filas, a.decisiones = [], []
        a.incidente_dia = set(self.act.incidente_dia)
        a.fijar_limite(limite)
        while True:
            if a.fin_paso()["incidente"]:
                return True
            if a.terminado or a.inicio_paso() is not None:
                return False


def dias_hasta_80(bateria, niveles: np.ndarray, temps: np.ndarray, umbral: float = 0.80,
                  max_anios: int = 30) -> float:
    """Días hasta que la salud real baja del umbral repitiendo el perfil del año (niveles y temperaturas de cada
    paso de 15 minutos) desde el estado final de la batería. Devuelve inf si no llega en max_anios."""
    b = bateria
    antes = np.r_[niveles[-1], niveles[:-1]]
    medio = (antes + niveles) / 2
    v = np.array([b._v(float(t), float(m)) for t, m in zip(temps, medio)])
    cic = np.array([b.f_cic * b.escala_ciclado / 2 * b._integral_pesos(x / 100, y / 100)
                    for x, y in zip(antes, niveles)])
    pc, soh, z = b.perdida_cal, b.soh, b.z
    if soh <= umbral:
        return 0.0
    n = len(v)
    for anio in range(max_anios):
        for i in range(n):
            t_eq = (pc / v[i]) ** (1 / z)
            dq = v[i] * (t_eq + DT_DIAS) ** z - pc
            pc += dq
            soh -= dq + cic[i]
            if soh <= umbral:
                return (anio * n + i + 1) * DT_DIAS
    return float("inf")


def politica(estrategia: str, riesgo: int):
    if estrategia == "gemelo":
        return GemeloPorLotes(riesgo)
    if estrategia == "oraculo":
        return Oraculo()
    if estrategia == "optimizada":
        return politica_optimizada()
    return politica_fija(int(estrategia))


def ejecutar(semilla: int, estrategia: str, riesgo: int = 90, factor_ciclado: float | None = None,
             datos: DatosUso | None = None, etiqueta: str = "") -> dict:
    """Simula un año con una estrategia y devuelve sus resultados (una fila de la evaluación) y el perfil del año."""
    datos = datos or leer_uso(ruta_uso(semilla))
    parametros = {"factor_ciclado": factor_ciclado} if factor_ciclado else None
    pol = politica(estrategia, riesgo)
    observador = pol.observar if estrategia == "gemelo" else None
    t0 = time.perf_counter()
    r = simular(datos, pol, seed_unidad=SEMILLA_UNIDAD, parametros=parametros, observador=observador)
    segundos = time.perf_counter() - t0
    dias, pasos, dec = r["dias"], r["pasos"], r["decisiones"]
    niveles = pasos["nivel"].to_numpy(dtype=float)
    temps = pasos["temperatura"].to_numpy(dtype=float)
    duracion = len(pasos) * DT_DIAS
    con_imprevisto = dias["imprevistos"].astype(str).str.len() > 0
    fila = {
        "etiqueta": etiqueta, "semilla": semilla, "estrategia": estrategia, "riesgo_dias": riesgo,
        "factor_ciclado": factor_ciclado or 1.0, "dias_simulados": round(duracion, 2),
        "incidentes": int(dias["incidente"].sum()),
        "incidentes_dia_con_imprevisto": int((dias["incidente"] & con_imprevisto).sum()),
        "dias_con_imprevisto": int(con_imprevisto.sum()),
        "recargas_emergencia": int(dias["recargas_emergencia"].sum()),
        "recargas_fuera_de_casa": int(dias["recargas_coche"].sum() + dias["recargas_clase"].sum()),
        "salud_inicial": float(pasos["soh_real"].iloc[0]), "salud_final": float(pasos["soh_real"].iloc[-1]),
        "dias_hasta_80": duracion + dias_hasta_80(r["bateria"], niveles, temps),
        "segundos": round(segundos, 1),
    }
    fila["perdida_puntos"] = fila["salud_inicial"] - fila["salud_final"]
    for limite in LIMITES:
        fila[f"noches_{limite}"] = int((dec["tope"] == limite).sum()) if "tope" in dec else 0
    if estrategia == "gemelo":
        fila["decisiones_dudosas"] = sum(x["dudosa"] for x in pol.registro)
        # REQ-0170: lo que el modelo de degradación estima al final del año, para compararlo con la extrapolación
        est = pol.degradacion.estimacion()
        obs, maximo = pol.degradacion.dias_hasta_80(), pol.degradacion.dias_hasta_80(max(LIMITES))
        fila |= {"mod002_salud": est["salud"], "mod002_salud_inf": est["inferior"], "mod002_salud_sup": est["superior"],
                 "mod002_dias_80": obs["mediana"], "mod002_dias_80_inf": obs["inferior"],
                 "mod002_dias_80_sup": obs["superior"], "mod002_dias_80_con_100": maximo["mediana"],
                 "mod002_dias_80_con_100_inf": maximo["inferior"], "mod002_dias_80_con_100_sup": maximo["superior"]}
    if estrategia == "oraculo":
        fila["noches_inevitables"] = sum(not x["evitable"] for x in pol.registro)
    return {"fila": fila, "bateria": r["bateria"], "niveles": niveles.astype(np.float32),
            "temps": temps.astype(np.float32), "dias": dias}


def euros_por_punto() -> float:
    return maqueta.cargar().euros_por_punto
