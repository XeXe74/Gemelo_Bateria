"""Modelo de decisión (MOD-003): límite de carga de cada noche a partir de los modelos de uso y de degradación.

Regla (REQ-0060): el límite más bajo cuya probabilidad de incidente al día siguiente no supera el riesgo aceptado,
o el 100 % si ninguno lo cumple. El riesgo aceptado es un incidente cada 30, 90 (por defecto) o 365 días.

Duda (REQ-0120): la decisión es dudosa cuando el límite más bajo cuyo intervalo del 90 % baja del riesgo aceptado
es al menos 10 puntos inferior al límite más bajo que lo cumple con todo su intervalo (el límite seguro). Con una
diferencia de 5 puntos no se pregunta, ya que la respuesta apenas cambiaría el desgaste (una mediana de 0,009 € en
el año de prueba), y se aplica directamente el límite seguro (registro de decisiones, DEC-16). Entonces se pregunta al
usuario si al día siguiente hará algo que no esté en el calendario, y el modelo de uso vuelve a simular el día con
su respuesta: sin imprevistos si dice que no y con uno seguro si dice que sí. Si no responde antes de la conexión
nocturna, se aplica el límite seguro, que es el más alto de los dudosos (REQ-0130).

Lo usan el servicio de decisión y la simulación por lotes (REQ-0200).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

VERSION = "MOD-003 v1.1"
LIMITES = (80, 85, 90, 95, 100)
RIESGO_DIAS = (30, 90, 365)
RIESGO_POR_DEFECTO = 90
DIFERENCIA_DUDA = 10  # puntos entre el límite más bajo posible y el seguro para preguntar
CONSUMO_DORMIR_H = 1.2


def _pct(x: float) -> str:
    return f"{100 * x:.2f}".replace(".", ",") + " %"


@dataclass
class Decision:
    limite: int  # límite con la regla (estimación puntual de la probabilidad)
    seguro: int  # límite que cumple el riesgo con todo su intervalo: el que se aplica si no hay respuesta
    dudosa: bool
    candidatos: list[int]
    probabilidades: dict
    costes: dict | None
    riesgo_dias: int
    consumo: dict | None = None
    respuesta: str | None = None  # «no» o «si», si el usuario respondió a la pregunta
    versiones: list[str] = field(default_factory=list)

    @property
    def regla(self) -> int:
        """Límite más bajo cuya probabilidad estimada no supera el riesgo, sin tener en cuenta su intervalo."""
        limites = sorted(self.probabilidades)
        return next((L for L in limites if self.probabilidades[L]["p"] <= 1 / self.riesgo_dias), limites[-1])

    @property
    def limite_aplicado(self) -> int:
        """Límite que se envía al cargador: con duda y sin respuesta, el seguro."""
        return self.seguro if self.dudosa and self.respuesta is None else self.limite

    def explicacion(self) -> str:
        L = self.limite_aplicado
        p = self.probabilidades[L]["p"]
        riesgo = 1 / self.riesgo_dias
        partes = []
        if self.consumo:
            c = self.consumo
            partes.append(f"Consumo previsto para mañana: {c['media']:.0f} % (entre {c['inferior']:.0f} y {c['superior']:.0f} %).")
        if L == max(self.probabilidades) and p > riesgo:
            partes.append(f"Límite del {L} %: ningún límite deja la probabilidad de quedarse sin batería fuera de casa por "
                          f"debajo del riesgo aceptado ({_pct(riesgo)}, un incidente cada {self.riesgo_dias} días); con el "
                          f"{L} % es del {_pct(p)}.")
        elif L > self.regla:
            r = self.probabilidades[self.regla]
            partes.append(f"Límite del {L} %: es el más bajo cuya probabilidad de quedarse sin batería fuera de casa "
                          f"({_pct(p)}) queda por debajo del riesgo aceptado ({_pct(riesgo)}, un incidente cada "
                          f"{self.riesgo_dias} días) con todo su margen estadístico. Con el {self.regla} % la "
                          f"estimación también queda por debajo ({_pct(r['p'])}), pero su intervalo llega al "
                          f"{_pct(r['superior'])}, por lo que no es seguro.")
        else:
            partes.append(f"Límite del {L} %: es el más bajo con una probabilidad de quedarse sin batería fuera de casa "
                          f"({_pct(p)}) por debajo del riesgo aceptado ({_pct(riesgo)}, un incidente cada "
                          f"{self.riesgo_dias} días).")
        if self.dudosa and self.respuesta is None:
            partes.append(f"La decisión era dudosa entre el {self.candidatos[0]} y el {self.candidatos[-1]} % y no hubo "
                          f"respuesta, por lo que se aplica el límite seguro.")
        elif self.respuesta:
            partes.append("Se ha tenido en cuenta la respuesta del usuario sobre los planes de mañana.")
        tope = max(self.probabilidades)
        if self.costes and L < tope:
            ahorro = self.costes[tope]["puntos"] - self.costes[L]["puntos"]
            euros = self.costes[tope]["euros"] - self.costes[L]["euros"]
            partes.append(f"Frente a cargar al {tope} %, ahorra {ahorro:.3f}".replace(".", ",")
                          + f" puntos de salud ({euros:.2f} €)".replace(".", ",") + ".")
        return " ".join(partes)


def decidir(probabilidades: dict, costes: dict | None = None, riesgo_dias: int = RIESGO_POR_DEFECTO,
            consumo: dict | None = None, respuesta: str | None = None, versiones: list[str] | None = None) -> Decision:
    """probabilidades: {límite: {"p", "inferior", "superior"}} del modelo de uso (MOD-001), con los límites que
    admite el cargador según la maqueta. Si ninguno cumple el riesgo, se elige el más alto."""
    limites = sorted(probabilidades)
    riesgo = 1 / riesgo_dias
    regla = next((L for L in limites if probabilidades[L]["p"] <= riesgo), limites[-1])
    seguro = next((L for L in limites if probabilidades[L]["superior"] <= riesgo), limites[-1])
    inferior = next((L for L in limites if probabilidades[L]["inferior"] <= riesgo), limites[-1])
    dudosa = seguro - inferior >= DIFERENCIA_DUDA and respuesta is None
    candidatos = [L for L in limites if inferior <= L <= seguro] if dudosa else [regla]
    # Sin respuesta ni pregunta (duda de solo 5 puntos o ninguna), se aplica el límite seguro, que coincide con la
    # regla cuando no hay duda. Con pregunta pendiente, limite_aplicado también da el seguro.
    limite = regla if respuesta is not None or dudosa else seguro
    return Decision(limite, seguro, dudosa, candidatos, probabilidades, costes, riesgo_dias, consumo, respuesta,
                    versiones or [VERSION])


def velocidad_carga(nivel: float) -> float:
    """% por hora con el cargador de 20 W (dato del fabricante, curva simplificada)."""
    if nivel < 50:
        return 100.0
    if nivel < 80:
        return 45.0
    if nivel < 95:
        return 20.0
    return 8.0


def hora_corte(nivel: float, limite: int, enchufe: datetime) -> datetime:
    """Instante estimado en que el cargador alcanza el límite y corta la carga."""
    t, paso = enchufe, timedelta(minutes=5)
    for _ in range(24 * 12):
        if nivel >= limite:
            return t
        nivel += (velocidad_carga(nivel) - CONSUMO_DORMIR_H) * paso / timedelta(hours=1)
        t += paso
    return t
