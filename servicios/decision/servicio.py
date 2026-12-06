"""Servicio de decisión (DEC): elige el límite de carga de cada noche con el modelo de decisión (MOD-003).

    - A partir de las 18:00 del día simulado pide al servicio de modelos la previsión del día siguiente, aplica el
      modelo de decisión con el riesgo aceptado y publica el límite previsto, la hora estimada de corte y la
      probabilidad y el coste de cada límite (REQ-0080 y REQ-0110). La previsión se repite si cambia el
      calendario, el riesgo aceptado o la respuesta del usuario.
    - Si la decisión es dudosa, pregunta al usuario a través del servicio de notificaciones si al día siguiente
      hará algo que no esté en el calendario (REQ-0120). Con su respuesta, el modelo de uso vuelve a simular el día
      sin imprevistos o con uno seguro (DEC-15).
    - Cuando el móvil se enchufa para dormir, decide el límite con el nivel real y publica la orden en
      gemelo/CHARGER1/limit/command y la recomendación con su explicación. Si la duda sigue sin respuesta, aplica el
      límite seguro (REQ-0130). Si el servicio de modelos no responde, aplica el límite por defecto del cargador
      según la maqueta y avisa al administrador.
    - La explicación de cada decisión empieza por los eventos del día siguiente, con el título del calendario
      (REQ-0400). Si ni con el límite más alto se cumple el riesgo aceptado, avisa al usuario una vez al día para
      que lleve el cargador (REQ-0420, DEC-34).
"""
from __future__ import annotations

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as Agotado
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from gemelo import decision as D
from gemelo import maqueta
from gemelo import senales as S
from gemelo.bus import T_RESPUESTA, Servicio

ZONA = ZoneInfo("Europe/Madrid")
HORA_PREVISION = 18
FIN_NOCHE = 7
LECTURAS = (S.LEVEL, S.PLUGGED, S.SLEEP, S.EVENTS_TOMORROW, S.FEEDBACK, S.RISK, S.SOH_ESTIMATE)
API = os.environ.get("MODELOS_URL", "http://modelos:8000/api/v1")
CLAVE_API = os.environ.get("MODELOS_CLAVE", "")
ESPERA_API_S = 3  # la orden tiene que salir en menos de 5 s (REQ-0300)
PAUSA_TRAS_FALLO_S = 30  # tras un fallo de la API, las previsiones no se reintentan durante 30 s
# Nombre de cada actividad, el mismo que en el panel, para los eventos sin título
NOMBRES = {"social": "Quedada", "cena": "Cena", "cine": "Cine", "noche_fuera": "Salida nocturna",
           "salida_corta": "Salida corta", "dia_fuera": "Día fuera", "gimnasio": "Gimnasio", "clase": "Clase",
           "clase_datos": "Clase compartiendo datos", "carplay": "Coche con CarPlay"}


class ErrorModelos(Exception):
    pass


def local(ts: str) -> datetime:
    return S.leer_iso(ts).astimezone(ZONA).replace(tzinfo=None)


def utc(t: datetime) -> str:
    return S.iso(t.replace(tzinfo=ZONA))


def fecha_calendario(t: datetime) -> date:
    """Día al que se refiere el calendario «de mañana» en el instante t (GDB-IDS-CAL)."""
    return t.date() if t.hour < FIN_NOCHE else t.date() + timedelta(days=1)


_EJECUTOR = ThreadPoolExecutor(max_workers=2)


def consultar(metodo: str, ruta: str, cuerpo: dict | None = None):
    """Llamada a la API del servicio de modelos con un tiempo máximo total, que incluye la resolución del nombre
    del servicio (el tiempo de espera de urllib no la cubre). Devuelve el campo «datos» de la envoltura."""
    futuro = _EJECUTOR.submit(_consultar, metodo, ruta, cuerpo)
    try:
        return futuro.result(timeout=ESPERA_API_S)
    except Agotado as e:
        raise ErrorModelos(f"{metodo} {ruta}: sin respuesta en {ESPERA_API_S} s") from e


def _consultar(metodo: str, ruta: str, cuerpo: dict | None = None):
    peticion = urllib.request.Request(
        API + ruta, method=metodo, data=None if cuerpo is None else json.dumps(cuerpo).encode("utf-8"),
        headers={"Authorization": f"Bearer {CLAVE_API}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(peticion, timeout=ESPERA_API_S) as r:
            sobre = json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            sobre = json.loads(e.read())
        except ValueError:
            raise ErrorModelos(f"{metodo} {ruta}: HTTP {e.code}") from e
        raise ErrorModelos(f"{metodo} {ruta}: {sobre.get('mensaje')} {sobre.get('errores')}") from e
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        raise ErrorModelos(f"{metodo} {ruta}: {e!r}") from e
    if sobre.get("estado") != "ok":
        raise ErrorModelos(f"{metodo} {ruta}: {sobre.get('mensaje')} {sobre.get('errores')}")
    return sobre.get("datos")


class Decisor:
    def __init__(self):
        self.s = Servicio("decision", [S.tema(n) for n in LECTURAS] + [T_RESPUESTA], hilo_propio=True)
        for n in LECTURAS:
            self.s.al_recibir(S.tema(n), self.recibir)
        self.s.al_recibir(T_RESPUESTA, self.respuesta)
        self.config = maqueta.cargar()
        self.ultimo: dict[str, dict] = {}
        self.riesgo = D.RIESGO_POR_DEFECTO
        self.evaluado: str | None = None  # ts de la última medida evaluada
        self.dormido_antes: int | None = None  # None hasta recibir la primera medida
        self.prevision_para: tuple | None = None  # clave de la última previsión publicada
        self.preguntas: dict[date, dict] = {}  # una pregunta como mucho por día
        self.decidido: set[date] = set()
        self.avisados: set[date] = set()  # días con aviso de riesgo alto (REQ-0420), uno como mucho por día
        self.fallo_api: float | None = None  # instante (reloj real) del último fallo de la API de modelos

    # --- Entradas -------------------------------------------------------------------------------------
    def recibir(self, _tema: str, carga: bytes) -> None:
        b = S.leer_senal(carga)
        if b is None:
            return
        self.ultimo[b["t"]] = b
        if b["t"] == S.RISK:
            if b["q"] == S.Q_OK and b["v"] in D.RIESGO_DIAS and b["v"] != self.riesgo:
                self.riesgo = int(b["v"])
                self.s.registro("info", f"Riesgo aceptado: un incidente cada {self.riesgo} días")
                self.prevision()
            return
        if b["t"] == S.EVENTS_TOMORROW:
            self.prevision()
        self.evaluar()

    def respuesta(self, _tema: str, carga: bytes) -> None:
        """Respuesta del usuario desde el panel: {"id": "PRE-aaaammdd", "respuesta": "si" | "no"}."""
        try:
            r = json.loads(carga)
        except ValueError:
            return
        pregunta = next((p for p in self.preguntas.values() if p["id"] == r.get("id")), None)
        if pregunta is None or r.get("respuesta") not in ("si", "no"):
            self.s.registro("aviso", f"Respuesta no válida o a una pregunta desconocida: {r}")
            return
        if pregunta["estado"] != "pendiente":
            self.s.registro("aviso", f"Respuesta a la pregunta {pregunta['id']} recibida tarde ({pregunta['estado']})")
            return
        pregunta["respuesta"], pregunta["estado"] = r["respuesta"], "respondida"
        self.s.registro("info", f"Respuesta del usuario a {pregunta['id']}: {r['respuesta']}")
        self.prevision()

    def _actual(self, nombre: str) -> dict | None:
        b = self.ultimo.get(nombre)
        return b if b and b["q"] == S.Q_OK and b["k"] in (S.K_OK, S.K_INCOMPATIBLE) else None

    # --- Decisión nocturna ----------------------------------------------------------------------------
    def evaluar(self) -> None:
        nivel, enchufado, dormir = (self._actual(n) for n in (S.LEVEL, S.PLUGGED, S.SLEEP))
        if not (nivel and enchufado and dormir):
            return
        ts = nivel["ts"]
        if enchufado["ts"] != ts or dormir["ts"] != ts or ts == self.evaluado:
            return  # todavía no han llegado las tres señales de la misma medida
        self.evaluado = ts
        # Conexión nocturna: el móvil pasa al modo Dormir enchufado. Tras un arranque del servicio, la
        # primera medida solo sirve para conocer el estado; si el móvil ya dormía, esa noche se aplica el
        # límite por defecto del cargador.
        conexion_nocturna = dormir["v"] == 1 and enchufado["v"] == 1 and self.dormido_antes == 0
        self.dormido_antes = dormir["v"]
        t = local(ts)
        if conexion_nocturna:
            self.decidir(float(nivel["v"]), t, ts)
        elif t.hour >= HORA_PREVISION or t.hour < FIN_NOCHE:
            self.prevision()

    def decidir(self, nivel: float, t: datetime, ts: str) -> None:
        dia = fecha_calendario(t)
        pregunta = self.preguntas.get(dia)
        try:
            # De noche siempre se intenta: la consulta tarda como mucho 3 s, dentro del plazo de 5 s.
            d, prev = self.calcular(dia, ts, nivel, pregunta, enchufe=ts)
        except ErrorModelos as e:
            limite = self.config.limite_por_defecto
            self.s.publicar(S.tema(S.COMMAND), S.senal(S.COMMAND, limite, ts=ts))
            self.s.registro("error", f"Sin respuesta del servicio de modelos ({e}); se aplica el límite por defecto")
            self.s.notificar("alarma", f"El servicio de modelos no responde. Esta noche se carga hasta el {limite} %, "
                                       f"el límite por defecto del cargador.", "administrador")
            self.decidido.add(dia)
            return
        self.s.publicar(S.tema(S.COMMAND), S.senal(S.COMMAND, d.limite_aplicado, ts=ts))
        self.decidido.add(dia)
        if pregunta and pregunta["estado"] == "pendiente":
            pregunta["estado"] = "sin respuesta"
        corte = D.hora_corte(nivel, d.limite_aplicado, t)
        self.publicar_recomendacion("decision", dia, d, prev, ts, corte)
        self.avisar_sin_margen(dia, d)
        self.s.registro("info", f"Decisión para el {dia:%d/%m/%Y}: límite del {d.limite_aplicado} %"
                                + (" (dudosa, sin respuesta: límite seguro)" if d.dudosa else ""))

    # --- Previsión desde las 18:00 ----------------------------------------------------------------------
    def prevision(self) -> None:
        nivel = self._actual(S.LEVEL)
        if nivel is None or self.dormido_antes:
            return
        t = local(nivel["ts"])
        if not (t.hour >= HORA_PREVISION or t.hour < FIN_NOCHE):
            return
        dia = fecha_calendario(t)
        if dia in self.decidido:
            return
        pregunta = self.preguntas.get(dia)
        cal = self.ultimo.get(S.EVENTS_TOMORROW, {})
        clave = (dia, cal.get("ts"), self.riesgo, pregunta and pregunta["respuesta"])
        if clave == self.prevision_para:
            return  # ya publicada con este calendario, este riesgo y esta respuesta
        if self.fallo_api is not None and time.monotonic() - self.fallo_api < PAUSA_TRAS_FALLO_S:
            return  # la API ha fallado hace poco: se espera antes de reintentar
        try:
            d, prev = self.calcular(dia, nivel["ts"], float(nivel["v"]), pregunta)
        except ErrorModelos as e:
            self.s.registro("error", f"No se pudo calcular la previsión de la noche: {e}")
            return
        self.prevision_para = clave
        if d.dudosa and pregunta is None:
            pregunta = self.preguntar(dia, d)
        enchufe = local(prev["enchufe"])
        corte = D.hora_corte(prev["nivel_al_enchufar"], d.limite_aplicado, enchufe)
        self.publicar_recomendacion("prevision", dia, d, prev, nivel["ts"], corte)
        self.avisar_sin_margen(dia, d)

    def preguntar(self, dia: date, d: D.Decision) -> dict:
        pregunta = {"id": f"PRE-{dia:%Y%m%d}", "para_dia": dia.isoformat(), "estado": "pendiente", "respuesta": None,
                    "texto": f"¿Mañana, {dia:%d/%m}, vas a hacer algo que no esté en el calendario, como salir por "
                             f"la tarde? El gemelo duda entre cargar hasta el {d.candidatos[0]} y el "
                             f"{d.candidatos[-1]} %. Si no respondes, cargará hasta el {d.seguro} %.",
                    "opciones": ["si", "no"], "candidatos": d.candidatos}
        self.preguntas[dia] = pregunta
        for viejo in [x for x in self.preguntas if x < dia - timedelta(days=7)]:
            del self.preguntas[viejo]
        self.s.notificar("informacion", pregunta["texto"], "operador", tipo="pregunta", id=pregunta["id"],
                         opciones=pregunta["opciones"], para_dia=pregunta["para_dia"])
        self.s.registro("info", f"Pregunta {pregunta['id']} enviada al usuario (duda entre el {d.candidatos[0]} y "
                                f"el {d.candidatos[-1]} %)")
        return pregunta

    def avisar_sin_margen(self, dia: date, d: D.Decision) -> None:
        """Si ni con el límite más alto se cumple el riesgo aceptado, avisa al usuario para que lleve el cargador.
        Como mucho una vez al día, aunque la previsión se repita (REQ-0420, DEC-34)."""
        if not d.sin_margen or dia in self.avisados:
            return
        self.avisados = {x for x in self.avisados if x >= dia - timedelta(days=7)} | {dia}
        L = d.limite_aplicado
        self.s.notificar("aviso", f"Para el {dia:%d/%m}, ni cargando al {L} % se llega con seguridad: la probabilidad "
                                  f"de quedarse sin batería fuera de casa es del {D._pct(d.probabilidades[L]['p'])}, "
                                  f"por encima del máximo aceptado (un día cada {d.riesgo_dias}). Conviene llevar el "
                                  f"cargador o una batería externa.", "operador")
        self.s.registro("info", f"Aviso de riesgo alto para el {dia:%d/%m/%Y}: ni con el {L} % se cumple el riesgo")

    def eventos_del_dia(self, dia: date, prev: dict) -> list[dict]:
        """Eventos en los que se basa la decisión: los del calendario, con su título, si son de ese día; si no, los
        que usó la previsión, con el nombre de la actividad."""
        cal = self.ultimo.get(S.EVENTS_TOMORROW)
        if cal and cal["q"] == S.Q_OK and cal["k"] == S.K_OK and isinstance(cal["v"], list)                 and fecha_calendario(local(cal["ts"])) == dia:
            fuente = [(e.get("titulo") or NOMBRES.get(e["actividad"], e["actividad"]), e["inicio"], e["fin"])
                      for e in cal["v"]]
        else:
            fuente = [(NOMBRES.get(e["actividad"], e["actividad"]), e["inicio"], e["fin"]) for e in prev.get("eventos", [])]
        return [{"nombre": n, "inicio": local(i), "fin": local(f)} for n, i, f in sorted(fuente, key=lambda x: x[1])]

    # --- Cálculo con los modelos ---------------------------------------------------------------------------
    def calcular(self, dia: date, ts: str, nivel: float, pregunta: dict | None, enchufe: str | None = None):
        respuesta = pregunta["respuesta"] if pregunta else None
        cuerpo = {"instante": ts, "nivel": nivel, "enchufe": enchufe,
                  "imprevisto": None if respuesta is None else respuesta == "si"}
        try:
            prev = consultar("POST", "/modelos/MOD-001/prevision", cuerpo)
            costes = consultar("GET", "/modelos/MOD-002/coste")
        except ErrorModelos:
            self.fallo_api = time.monotonic()
            raise
        if self.fallo_api is not None:
            self.fallo_api = None
            self.s.registro("info", "El servicio de modelos vuelve a responder")
        probabilidades = {int(L): p for L, p in prev["probabilidad"].items()}
        costes = {int(L): c for L, c in costes.items()} if costes else None
        versiones = [prev["version"], self.version_mod002(), D.VERSION]
        d = D.decidir(probabilidades, costes, self.riesgo, prev["consumo"], respuesta, versiones,
                      self.eventos_del_dia(dia, prev))
        return d, prev

    def version_mod002(self) -> str:
        est = self.ultimo.get(S.SOH_ESTIMATE)
        return est["v"]["version"] if est else self.config.versiones_modelos.get("MOD-002", "MOD-002")

    def publicar_recomendacion(self, tipo: str, dia: date, d: D.Decision, prev: dict, ts: str, corte: datetime) -> None:
        estimacion = self.ultimo.get(S.SOH_ESTIMATE, {}).get("v")
        cal = self.ultimo.get(S.EVENTS_TOMORROW)
        nota = "" if not cal or (cal["q"] == S.Q_OK and cal["k"] == S.K_OK) else \
            f" Nota: calendario con Q = {cal['q']} y K = {cal['k']}."
        pregunta = self.preguntas.get(dia)
        v = {
            "tipo": tipo, "para_dia": dia.isoformat(), "limite": d.limite_aplicado, "limite_regla": d.regla,
            "limite_seguro": d.seguro, "dudosa": d.dudosa, "candidatos": d.candidatos, "riesgo_dias": d.riesgo_dias,
            "consumo_previsto": round(d.consumo["media"], 1) if d.consumo else None,
            "consumo": {k: round(x, 1) for k, x in d.consumo.items()} if d.consumo else None,
            "probabilidades": {str(L): {k: round(x, 5) for k, x in p.items()} for L, p in d.probabilidades.items()},
            "costes": {str(L): c for L, c in d.costes.items()} if d.costes else None,
            "nivel_al_enchufar": prev["nivel_al_enchufar"], "hora_enchufe_estimada": prev["enchufe"],
            "hora_corte_estimada": utc(corte),
            "pregunta": {k: pregunta[k] for k in ("id", "texto", "estado", "respuesta")} if pregunta else None,
            "explicacion": d.explicacion() + nota,
            "datos": {"eventos": prev["eventos"], "dias_aprendidos": prev.get("dias_aprendidos"),
                      "salud_estimada": estimacion and {k: estimacion[k] for k in ("salud", "inferior", "superior")}},
            "modelos": d.versiones,
        }
        self.s.publicar(S.tema(S.RECOMMENDATION), S.senal(S.RECOMMENDATION, v, ts=ts), retener=True)

    def ejecutar(self) -> None:
        if self.config.versiones_modelos.get("MOD-003") != D.VERSION:
            self.s.registro("aviso", f"La maqueta indica {self.config.versiones_modelos.get('MOD-003')} y el servicio "
                                     f"ejecuta {D.VERSION}")
        self.s.ejecutar()


if __name__ == "__main__":
    Decisor().ejecutar()
