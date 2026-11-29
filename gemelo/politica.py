"""El gemelo completo para la simulación por lotes: los tres modelos con lo que vería el gemelo en operación.

Recibe las mismas medidas que el conector publicaría (a través del observador de sim.simulador.simular) y decide
cada noche con el modelo de decisión. En la simulación por lotes no hay usuario que responda a las preguntas, así
que en las decisiones dudosas se aplica el límite seguro, como cuando el usuario no responde (REQ-0130).
"""
from __future__ import annotations

from datetime import datetime

from .decision import RIESGO_POR_DEFECTO, decidir
from .degradacion import ModeloDegradacion
from .uso import ModeloUso


class GemeloPorLotes:
    def __init__(self, riesgo_dias: int = RIESGO_POR_DEFECTO):
        self.riesgo_dias = riesgo_dias
        self.uso = ModeloUso()
        self.degradacion = ModeloDegradacion()
        self.registro: list[dict] = []

    def observar(self, t: datetime, m: dict) -> None:
        self.uso.registrar(t, m["nivel"], m["enchufado"], m["modo_dormir"])
        self.degradacion.registrar(m["nivel"], m["temperatura"], m["enchufado"], m["modo_dormir"], m["limite"])
        if t.hour == 12 and t.minute == 0:  # la salud de Ajustes se actualiza una vez al día
            self.degradacion.observar_salud(int(m["salud"]))

    def __call__(self, ctx) -> int:
        self.uso.calendario(ctx.manana, ctx.calendario_manana)
        prev = self.uso.prevision(ctx.manana, ctx.calendario_manana, ctx.nivel, ctx.momento, semilla=len(self.registro))
        costes = self.degradacion.coste_limites() if len(self.degradacion.perfil) >= 96 else None
        d = decidir(prev["probabilidad"], costes, self.riesgo_dias, prev["consumo"])
        self.registro.append({"dia": ctx.manana, "limite": d.limite_aplicado, "dudosa": d.dudosa,
                              "p": prev["probabilidad"][d.limite_aplicado]["p"], "consumo": prev["consumo"]["media"]})
        return d.limite_aplicado
