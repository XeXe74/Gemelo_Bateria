"""El gemelo completo para la simulación por lotes: los tres modelos con lo que vería el gemelo en operación.

Recibe las mismas medidas que el conector publicaría (a través del observador de sim.simulador.simular) y decide
cada noche con el modelo de decisión. En la simulación por lotes no hay usuario que responda a las preguntas, así
que en las decisiones dudosas se aplica el límite seguro, como cuando el usuario no responde (REQ-0130).
Los datos del activo (salud as-built, límites del cargador, umbral y coste de la sustitución) salen de la maqueta
digital, igual que en el servicio de modelos.
"""
from __future__ import annotations

from datetime import datetime

from . import maqueta
from .decision import RIESGO_POR_DEFECTO, decidir
from .degradacion import ModeloDegradacion
from .uso import ModeloUso


class GemeloPorLotes:
    def __init__(self, riesgo_dias: int = RIESGO_POR_DEFECTO, config: maqueta.Configuracion | None = None):
        self.riesgo_dias = riesgo_dias
        self.config = config or maqueta.cargar()
        self.uso = ModeloUso()
        self.degradacion = nuevo_modelo_degradacion(self.config)
        self.registro: list[dict] = []

    def observar(self, t: datetime, m: dict) -> None:
        self.uso.registrar(t, m["nivel"], m["enchufado"], m["modo_dormir"])
        self.degradacion.registrar(m["nivel"], m["temperatura"], m["enchufado"], m["modo_dormir"], m["limite"])
        if t.hour == 12 and t.minute == 0:  # la salud de Ajustes se actualiza una vez al día
            self.degradacion.observar_salud(int(m["salud"]))

    def __call__(self, ctx) -> int:
        limites = self.config.limites
        self.uso.calendario(ctx.manana, ctx.calendario_manana)
        # La misma semilla que usa el servicio de modelos (la fecha prevista), para que los lotes y la operación
        # tomen las mismas decisiones con los mismos datos (REQ-0200)
        prev = self.uso.prevision(ctx.manana, ctx.calendario_manana, ctx.nivel, ctx.momento,
                                  semilla=ctx.manana.toordinal(), limites=limites)
        costes = self.degradacion.coste_limites(limites) if len(self.degradacion.perfil) >= 96 else None
        d = decidir(prev["probabilidad"], costes, self.riesgo_dias, prev["consumo"])
        self.registro.append({"dia": ctx.manana, "limite": d.limite_aplicado, "dudosa": d.dudosa,
                              "p": prev["probabilidad"][d.limite_aplicado]["p"], "consumo": prev["consumo"]["media"]})
        return d.limite_aplicado


def nuevo_modelo_degradacion(config: maqueta.Configuracion, salud_inicial: int | None = None) -> ModeloDegradacion:
    """Modelo de degradación con los datos de BAT1 de la maqueta (o con la salud de una batería nueva)."""
    return ModeloDegradacion(salud_inicial=salud_inicial or config.salud_inicial, umbral=config.umbral_sustitucion,
                             euros_por_punto=config.euros_por_punto)
