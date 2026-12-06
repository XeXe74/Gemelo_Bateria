"""Servicio de modelos (MUS y MDG): el modelo de uso (MOD-001) y el de degradación (MOD-002) en operación.

    - Aprende de las señales del gemelo: con cada medida de 15 minutos (nivel, temperatura, conexión, modo Dormir y
      salud de Ajustes) actualiza los dos modelos, y con el calendario del día siguiente guarda los eventos de
      cada día para asignar el consumo a cada actividad.
    - Una vez al día, al recibir la salud de Ajustes de las 12:00, actualiza la estimación de la salud real y
      publica gemelo/GD/PHONE1/BAT1/soh_estimate con su intervalo del 90 % y la fecha estimada de llegada al umbral
      de sustitución, con la estrategia observada y cargando siempre al máximo (REQ-0160 y REQ-0170). Si faltan
      menos días que la antelación de la tarea MNT-01 de la maqueta, envía el aviso de mantenimiento (REQ-0180).
    - Ofrece una API REST con la versión, las entradas, las salidas y los parámetros de cada modelo, la previsión
      del día siguiente y el coste de cada límite. La API solo consulta: no permite modificar los modelos
      (REQ-0340).
    - Lee de la maqueta digital la salud as-built de la batería, el umbral y el coste de su sustitución, la
      antelación del aviso y los límites del cargador. Si la salud sube sin una sustitución registrada en el
      historial de la maqueta, avisa al administrador; si está registrada, reinicia el modelo de degradación.
    - Vigila los rangos de las fichas de los modelos (DEC-23). MOD-001: un consumo de actividad del día fuera de su
      intervalo del 90 % (fuera del rango nominal) deja un aviso en el registro, y si en los últimos 7 días cae
      dentro menos del 80 % de las veces (fuera del rango validado), envía una alarma al administrador para
      revalidarlo. MOD-002: temperatura fuera del rango nominal (de 15 a 35 °C), aviso en el registro; fuera del
      rango validado (de 0 a 45 °C, o más de 35 °C por encima del 90 % de carga), alarma al administrador; y salud
      de Ajustes fuera del intervalo del 90 % 7 días seguidos, alarma de revalidación. Como mucho, un aviso o una
      alarma de cada tipo al día.
    - Guarda su estado una vez por día simulado y al detenerse, y al reiniciarse continúa desde ese punto.

La envoltura de las respuestas de la API es {"estado", "mensaje", "datos", "errores"}.
"""
from __future__ import annotations

import hmac
import json
import logging
import os
import pickle
import threading
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from gemelo import maqueta
from gemelo import senales as S
from gemelo import uso as U
from gemelo.bus import Servicio
from gemelo.politica import nuevo_modelo_degradacion

ZONA = ZoneInfo("Europe/Madrid")
FIN_NOCHE = 7
HORA_SALUD = 12
MEDIDA = (S.LEVEL, S.TEMPERATURE, S.PLUGGED, S.SLEEP, S.SOH)
LECTURAS = MEDIDA + (S.FEEDBACK, S.EVENTS_TOMORROW)
# Lo que se guarda en el punto de guardado
GUARDADO = ("uso", "degradacion", "limite", "ultimo_ts", "ultimo_t", "dia_salud", "sustituciones_aplicadas",
            "discrepancia", "aviso_mnt", "ultima_estimacion", "dia_guardado", "aviso_mod001", "fuera_intervalo",
            "aviso_mod002", "dias_temperatura")
ESTADO = Path(os.environ.get("ESTADO", "/datos/modelos.pkl"))
PUERTO_API = int(os.environ.get("PUERTO_API", "8000"))
CLAVE_API = os.environ.get("MODELOS_CLAVE", "")
PERFIL_MINIMO = 96  # un día de medidas para proyectar y calcular costes
# Rangos de MOD-002 (ficha del modelo): temperatura nominal y validada, en °C
TEMP_NOMINAL = (15.0, 35.0)
TEMP_VALIDADA = (0.0, 45.0)
NIVEL_ALTO, TEMP_ALTA = 90.0, 35.0  # combinación fuera del rango validado
DIAS_FUERA_INTERVALO = 7


def local(ts: str) -> datetime:
    return S.leer_iso(ts).astimezone(ZONA).replace(tzinfo=None)


def utc(t: datetime) -> str:
    return S.iso(t.replace(tzinfo=ZONA))


def fecha_calendario(t: datetime) -> date:
    return t.date() if t.hour < FIN_NOCHE else t.date() + timedelta(days=1)


class Modelos:
    def __init__(self):
        self.s = Servicio("modelos", [S.tema(n) for n in LECTURAS], hilo_propio=True)
        for n in LECTURAS:
            self.s.al_recibir(S.tema(n), self.recibir)
        self.cerrojo = threading.RLock()
        self.config = maqueta.cargar()
        self.clave_estado = f"{U.VERSION}|{self.config.versiones_modelos.get('MOD-002')}"
        self.pendientes: dict[str, dict] = {}
        self.reiniciar()
        self.cargar_estado()

    # --- Estado -------------------------------------------------------------------------------------
    def reiniciar(self, motivo: str = "") -> None:
        self.uso = U.ModeloUso()
        self.degradacion = nuevo_modelo_degradacion(self.config)
        self.limite = self.config.limite_por_defecto
        self.ultimo_ts: str | None = None
        self.ultimo_t: datetime | None = None
        self.dia_salud: date | None = None
        self.sustituciones_aplicadas: set[str] = set()
        self.discrepancia: int | None = None
        self.aviso_mnt = False
        self.ultima_estimacion: dict | None = None
        self.dia_guardado: date | None = None
        self.aviso_mod001 = False
        self.fuera_intervalo = 0
        self.aviso_mod002 = False
        self.dias_temperatura: dict[str, date] = {}
        if motivo:
            self.s.registro("aviso", f"Modelos reiniciados: {motivo}")

    def cargar_estado(self) -> bool:
        if not ESTADO.exists():
            return False
        try:
            with ESTADO.open("rb") as f:
                clave, estado = pickle.load(f)
        except Exception as e:  # fichero dañado o de otra versión del código
            self.s.registro("aviso", f"No se pudo leer el estado guardado ({e!r}); los modelos empiezan de cero")
            return False
        if clave != self.clave_estado:
            self.s.registro("aviso", f"Estado guardado de otra versión de los modelos ({clave}); empiezan de cero")
            return False
        self.__dict__.update({k: estado[k] for k in GUARDADO if k in estado})
        self.s.registro("info", f"Estado de los modelos recuperado hasta {self.ultimo_ts}")
        return True

    def guardar_estado(self) -> None:
        with self.cerrojo:
            estado = {k: getattr(self, k) for k in GUARDADO}
            tmp = ESTADO.with_suffix(".tmp")
            with tmp.open("wb") as f:
                pickle.dump((self.clave_estado, estado), f)
            tmp.replace(ESTADO)

    # --- Señales ---------------------------------------------------------------------------------------
    def recibir(self, _tema: str, carga: bytes) -> None:
        b = S.leer_senal(carga)
        if b is None:
            return
        with self.cerrojo:
            if b["t"] == S.FEEDBACK:
                if b["q"] == S.Q_OK and b["k"] == S.K_OK:
                    self.limite = int(b["v"])
            elif b["t"] == S.EVENTS_TOMORROW:
                if b["q"] == S.Q_OK and b["k"] == S.K_OK and isinstance(b["v"], list):
                    eventos = [{"inicio": local(e["inicio"]), "fin": local(e["fin"]), "actividad": e["actividad"]}
                               for e in b["v"]]
                    self.uso.calendario(fecha_calendario(local(b["ts"])), eventos)
            else:
                self.pendientes.setdefault(b["ts"], {})[b["t"]] = b
                if len(self.pendientes[b["ts"]]) == len(MEDIDA):
                    self.procesar(b["ts"], self.pendientes.pop(b["ts"]))
                for viejo in sorted(self.pendientes)[:-4]:  # medidas incompletas que ya no se completarán
                    del self.pendientes[viejo]

    def procesar(self, ts: str, m: dict[str, dict]) -> None:
        t = local(ts)
        # La calidad se comprueba antes que la fecha: las señales sin inicializar que el conector publica al arrancar
        # llevan la hora real, que en una simulación acelerada parece una vuelta atrás y no debe reiniciar los modelos.
        validas = all(b["q"] == S.Q_OK and b["k"] in (S.K_OK, S.K_INCOMPATIBLE) for b in m.values())
        if not validas:
            return  # sin calidad suficiente no se aprende de esa medida
        if self.ultimo_t is not None and t <= self.ultimo_t:
            if self.ultimo_t - t > timedelta(days=1):  # el activo ha vuelto a empezar el periodo simulado
                self.reiniciar(f"el activo vuelve a empezar en {t:%d/%m/%Y}")
            else:
                return  # medida repetida (por ejemplo, tras una solicitud de histórico)
        nivel, temp = float(m[S.LEVEL]["v"]), float(m[S.TEMPERATURE]["v"])
        enchufado, dormir = int(m[S.PLUGGED]["v"]), int(m[S.SLEEP]["v"])
        dt_h = 0.25 if self.ultimo_t is None else min(24.0, max(0.25, (t - self.ultimo_t) / timedelta(hours=1)))
        dias = self.uso.dias_aprendidos
        self.uso.registrar(t, nivel, enchufado, dormir)
        if self.uso.dias_aprendidos != dias:
            self.vigilar_uso(t)
        self.degradacion.registrar(nivel, temp, enchufado, dormir, self.limite, dt_h)
        self.vigilar_temperatura(temp, nivel, t)
        self.ultimo_ts, self.ultimo_t = ts, t
        salud = m[S.SOH]
        if salud["k"] == S.K_INCOMPATIBLE:
            self.salud_sube(int(salud["v"]), t)
        if t.hour >= HORA_SALUD and self.dia_salud != t.date():
            self.dia_salud = t.date()
            self.observar_salud(int(salud["v"]), t, ts)
        if self.dia_guardado != t.date():
            self.dia_guardado = t.date()
            self.guardar_estado()

    # --- Vigilancia de los rangos de los modelos (DEC-23) -------------------------------------------------------
    def vigilar_uso(self, t: datetime) -> None:
        ultimo = self.uso.comprobaciones[-1] if self.uso.comprobaciones else []
        if not all(ultimo):
            self.s.registro("aviso", f"MOD-001 fuera de su rango nominal: {len(ultimo) - sum(ultimo)} de "
                                     f"{len(ultimo)} consumos del día terminado el {t:%d/%m/%Y} fuera de su "
                                     f"intervalo del 90 %")
        cob = self.uso.cobertura()
        if cob is None:
            return
        fraccion, n = cob
        if fraccion < U.COBERTURA_MINIMA and not self.aviso_mod001:
            self.aviso_mod001 = True
            self.s.notificar("alarma", f"MOD-001 fuera de su rango validado: en los últimos {U.COBERTURA_DIAS} días, el consumo observado solo ha "
                                      f"caído dentro del intervalo previsto en el {100 * fraccion:.0f} % de las "
                                      f"{n} comprobaciones (mínimo {100 * U.COBERTURA_MINIMA:.0f} %). La rutina del "
                                      f"usuario ha podido cambiar: hay que revalidar el modelo de uso.",
                             "administrador", modelo="MOD-001", cobertura=round(fraccion, 3))
        elif fraccion >= U.COBERTURA_MINIMA and self.aviso_mod001:
            self.aviso_mod001 = False
            self.s.registro("info", f"MOD-001 vuelve a su rango validado ({100 * fraccion:.0f} % de cobertura)")

    def vigilar_temperatura(self, temp: float, nivel: float, t: datetime) -> None:
        if not TEMP_VALIDADA[0] <= temp <= TEMP_VALIDADA[1] or (temp > TEMP_ALTA and nivel > NIVEL_ALTO):
            if self.dias_temperatura.get("alarma") != t.date():
                self.dias_temperatura["alarma"] = t.date()
                self.s.notificar("alarma", f"MOD-002 fuera de su rango validado: batería a {temp:.1f} °C con un "
                                           f"{nivel:.0f} % de carga el {t:%d/%m/%Y %H:%M}. La estimación de la salud "
                                           f"de ese periodo no es fiable.", "administrador", modelo="MOD-002",
                                 elemento="BAT1", temperatura=temp, nivel_carga=nivel)
        elif not TEMP_NOMINAL[0] <= temp <= TEMP_NOMINAL[1]:
            if self.dias_temperatura.get("aviso") != t.date():
                self.dias_temperatura["aviso"] = t.date()
                self.s.registro("aviso", f"MOD-002 fuera de su rango nominal: batería a {temp:.1f} °C el "
                                         f"{t:%d/%m/%Y %H:%M}")

    def vigilar_salud(self, valor: int) -> None:
        """Compara la salud entera de Ajustes con el intervalo de la última estimación, antes de actualizarla."""
        est = self.ultima_estimacion
        if est is None:
            return
        fuera = valor + 0.5 < est["inferior"] or valor - 0.5 > est["superior"]
        self.fuera_intervalo = self.fuera_intervalo + 1 if fuera else 0
        if self.fuera_intervalo >= DIAS_FUERA_INTERVALO and not self.aviso_mod002:
            self.aviso_mod002 = True
            self.s.notificar("alarma", f"MOD-002 fuera de su rango validado: la salud de Ajustes ({valor} %) lleva {self.fuera_intervalo} días "
                                      f"fuera del intervalo del 90 % de la estimación ({est['inferior']:.1f} a "
                                      f"{est['superior']:.1f} %). Hay que revalidar el modelo de degradación.",
                             "administrador", modelo="MOD-002", elemento="BAT1", valor=valor)
        elif not fuera:
            self.aviso_mod002 = False

    # --- Salud de la batería ------------------------------------------------------------------------------
    def salud_sube(self, valor: int, t: datetime) -> None:
        """La salud de Ajustes ha subido más de un punto (K = 80): solo es posible con una batería nueva."""
        self.config = maqueta.cargar()  # el historial de la maqueta puede haberse actualizado
        nuevas = [s for s in self.config.sustituciones if s.fecha not in self.sustituciones_aplicadas]
        if nuevas:
            s = nuevas[-1]
            self.sustituciones_aplicadas.update(x.fecha for x in nuevas)
            self.degradacion = nuevo_modelo_degradacion(self.config, s.salud_pct or valor)
            self.discrepancia, self.aviso_mnt = None, False
            self.fuera_intervalo, self.aviso_mod002, self.ultima_estimacion = 0, False, None
            self.s.registro("info", f"Sustitución de la batería del {s.fecha} aplicada: el modelo de degradación "
                                    f"empieza de nuevo con una salud del {s.salud_pct or valor} %")
            self.s.notificar("informacion", f"Se ha registrado la sustitución de la batería ({s.fecha}). La "
                                            f"estimación de la salud empieza de nuevo.", "operador")
        elif self.discrepancia is None:
            self.discrepancia = valor
            self.s.notificar("aviso", f"La salud de la batería ha subido al {valor} % el {t:%d/%m/%Y} sin una "
                                      f"sustitución registrada en la maqueta digital. La estimación no tiene en "
                                      f"cuenta ese valor hasta que se registre la sustitución o se compruebe el dato.",
                             "administrador", elemento="BAT1", valor=valor)

    def observar_salud(self, valor: int, t: datetime, ts: str) -> None:
        if self.discrepancia is not None:
            nuevas = [s for s in maqueta.cargar().sustituciones if s.fecha not in self.sustituciones_aplicadas]
            if nuevas:
                self.salud_sube(valor, t)
            elif valor >= self.discrepancia - 1:
                return  # el dato discrepante no se usa en la estimación
            else:
                self.discrepancia = None
        self.vigilar_salud(valor)
        self.degradacion.observar_salud(valor)
        est = self.estimacion(t)
        self.ultima_estimacion = est
        self.s.publicar(S.tema(S.SOH_ESTIMATE), S.senal(S.SOH_ESTIMATE, est, ts=ts), retener=True)
        llegada = est.get("llegada_umbral")
        if llegada and not self.aviso_mnt and llegada["dias"]["mediana"] < self.config.aviso_previo_dias:
            self.aviso_mnt = True
            self.s.notificar("aviso", f"Tarea MNT-01: la salud de la batería llegará al "
                                      f"{self.config.umbral_sustitucion} % hacia el {llegada['fecha']}, en unos "
                                      f"{llegada['dias']['mediana']:.0f} días. Conviene programar la sustitución "
                                      f"({self.config.coste_sustitucion:.0f} €).", "operador", tarea="MNT-01")

    def estimacion(self, t: datetime) -> dict:
        e = self.degradacion.estimacion()
        r = {"salud": round(e["salud"], 2), "inferior": round(e["inferior"], 2), "superior": round(e["superior"], 2),
             "factor_unidad": round(e["factor"], 3), "umbral": self.config.umbral_sustitucion,
             "version": e["version"], "maqueta": self.config.version}
        if len(self.degradacion.perfil) >= PERFIL_MINIMO:
            for clave, limite in (("llegada_umbral", None), ("llegada_umbral_maximo", max(self.config.limites))):
                d = self.degradacion.dias_hasta_80(limite)
                r[clave] = {"limite": limite or "observado", "fecha": (t.date() + timedelta(days=d["mediana"])).isoformat(),
                            "dias": {k: round(v) for k, v in d.items()}}
        return r

    # --- Consultas de la API ------------------------------------------------------------------------------
    def prevision(self, peticion: dict) -> dict:
        t = local(peticion["instante"])
        nivel = float(peticion["nivel"])
        with self.cerrojo:
            if peticion.get("enchufe"):
                enchufe, nivel_enchufe = local(peticion["enchufe"]), nivel
            else:
                enchufe, nivel_enchufe = self.uso.estimar_enchufe(t, nivel)
            fecha = fecha_calendario(enchufe)
            eventos = self.uso.calendarios.get(fecha, [])
            imprevisto = peticion.get("imprevisto")
            r = self.uso.prevision(fecha, eventos, nivel_enchufe, enchufe, semilla=fecha.toordinal(),
                                   imprevisto=None if imprevisto is None else bool(imprevisto),
                                   limites=self.config.limites)
        r["fecha"] = fecha.isoformat()
        r["enchufe"] = utc(enchufe)
        r["nivel_al_enchufar"] = round(nivel_enchufe, 1)
        r["eventos"] = [{"inicio": utc(e["inicio"]), "fin": utc(e["fin"]), "actividad": e["actividad"]} for e in eventos]
        return r

    def coste(self) -> dict | None:
        with self.cerrojo:
            if len(self.degradacion.perfil) < PERFIL_MINIMO:
                return None
            return {L: {"puntos": round(c["puntos"], 5), "euros": round(c["euros"], 4)}
                    for L, c in self.degradacion.coste_limites(self.config.limites).items()}

    def fichas(self) -> dict:
        with self.cerrojo:
            leyes = self.degradacion.leyes
            return {
                "MOD-001": {
                    "id": "MOD-001", "nombre": "Modelo de uso", "version": U.VERSION, "tipo": "basado en datos (nivel 2)",
                    "elementos": ["PHONE1", "USER1", "CAL1"],
                    "entradas": [S.LEVEL, S.PLUGGED, S.SLEEP, S.EVENTS_TOMORROW],
                    "salidas": ["consumo previsto del día siguiente (%, media e intervalo del 90 %)",
                                "probabilidad de incidente con cada límite, con su intervalo del 90 %"],
                    "parametros": self.uso.parametros(),
                    "rango_validado": "rutina del usuario con los tipos de actividad del calendario; se sale de él "
                                      "si el consumo de cada actividad cae dentro de su intervalo del 90 % menos del "
                                      "80 % de las veces en 7 días",
                    "cobertura_7_dias": None if (c := self.uso.cobertura()) is None else round(c[0], 3),
                    "consultas": ["POST /api/v1/modelos/MOD-001/prevision"],
                },
                "MOD-002": {
                    "id": "MOD-002", "nombre": "Modelo de degradación", "version": leyes.version,
                    "tipo": "analítico (nivel 3)", "elementos": ["BAT1"],
                    "entradas": [S.LEVEL, S.TEMPERATURE, S.PLUGGED, S.SLEEP, S.SOH, S.FEEDBACK],
                    "salidas": [S.SOH_ESTIMATE, "coste de cada límite (puntos de salud y €)"],
                    "parametros": {"exponente_tiempo": leyes.z, "zonas_ciclado": leyes.zonas, "pesos_ciclado": leyes.pesos,
                                   "escala_ciclado": leyes.escala_ciclado, "factor_unidad_estimado":
                                   round(self.degradacion.estimacion()["factor"], 3),
                                   "umbral_sustitucion_pct": self.config.umbral_sustitucion,
                                   "euros_por_punto": round(self.config.euros_por_punto, 3)},
                    "rango_validado": "de 0 a 45 °C, salvo por encima del 90 % de carga a más de 35 °C",
                    "rango_nominal": "de 15 a 35 °C",
                    "dias_fuera_intervalo": self.fuera_intervalo,
                    "consultas": ["GET /api/v1/modelos/MOD-002/estimacion", "GET /api/v1/modelos/MOD-002/coste"],
                },
            }

    def resumen(self) -> dict:
        with self.cerrojo:
            return {"ultima_medida": self.ultimo_ts, "dias_aprendidos": self.uso.dias_aprendidos,
                    "maqueta": self.config.version, "conectado": self.s.cliente.is_connected()}

    # --- Ciclo de vida --------------------------------------------------------------------------------------
    def comprobar_versiones(self) -> None:
        """La maqueta recoge la versión de cada modelo (sincronización de modelos y maqueta)."""
        propias = {"MOD-001": U.VERSION, "MOD-002": self.degradacion.leyes.version}
        for ident, version in propias.items():
            if self.config.versiones_modelos.get(ident) != version:
                self.s.registro("aviso", f"La maqueta indica {self.config.versiones_modelos.get(ident)} y el servicio "
                                         f"ejecuta {version}")

    def ejecutar(self) -> None:
        self.comprobar_versiones()
        self.servidor = ThreadingHTTPServer(("0.0.0.0", PUERTO_API), crear_manejador(self))
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.s.registro("info", f"API de modelos disponible en el puerto {PUERTO_API}")
        try:
            self.s.ejecutar()
        finally:
            self.servidor.shutdown()
            self.guardar_estado()


def respuesta(estado: str, mensaje: str, datos=None, errores: list | None = None) -> dict:
    return {"estado": estado, "mensaje": mensaje, "datos": datos, "errores": errores or []}


def crear_manejador(m: Modelos):
    class Manejador(BaseHTTPRequestHandler):
        def log_message(self, formato, *args):
            logging.debug("API: " + formato, *args)

        def enviar(self, codigo: int, cuerpo: dict) -> None:
            datos = json.dumps(cuerpo, ensure_ascii=False, default=str).encode("utf-8")
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            self.wfile.write(datos)

        def autorizado(self) -> bool:
            recibida = self.headers.get("Authorization", "")
            if CLAVE_API and hmac.compare_digest(recibida, f"Bearer {CLAVE_API}"):
                return True
            self.enviar(401, respuesta("error", "Petición no autorizada", errores=["Falta la clave de la API o no es válida"]))
            return False

        def do_GET(self):
            ruta = urlparse(self.path).path.rstrip("/")
            if ruta == "/api/v1/salud":
                return self.enviar(200, respuesta("ok", "Servicio de modelos activo", m.resumen()))
            if not self.autorizado():
                return
            try:
                if ruta == "/api/v1/modelos":
                    fichas = m.fichas()
                    lista = [{k: f[k] for k in ("id", "nombre", "version", "tipo")} for f in fichas.values()]
                    return self.enviar(200, respuesta("ok", f"{len(lista)} modelos", lista))
                if ruta.startswith("/api/v1/modelos/") and ruta.count("/") == 4:
                    ident = ruta.rsplit("/", 1)[1]
                    ficha = m.fichas().get(ident)
                    if ficha is None:
                        return self.enviar(404, respuesta("error", f"No existe el modelo {ident}", errores=[ident]))
                    return self.enviar(200, respuesta("ok", f"Ficha de {ident}", ficha))
                if ruta == "/api/v1/modelos/MOD-002/estimacion":
                    with m.cerrojo:
                        est = m.ultima_estimacion
                    if est is None:
                        return self.enviar(200, respuesta("ok", "Todavía no hay ninguna estimación de la salud"))
                    return self.enviar(200, respuesta("ok", "Última estimación de la salud de la batería", est))
                if ruta == "/api/v1/modelos/MOD-002/coste":
                    coste = m.coste()
                    if coste is None:
                        return self.enviar(200, respuesta("ok", "Aún no hay un día completo de medidas para calcular el coste"))
                    return self.enviar(200, respuesta("ok", "Pérdida de salud de un día típico con cada límite", coste))
                return self.enviar(404, respuesta("error", "Recurso no encontrado", errores=[ruta]))
            except Exception as e:
                m.s.registro("error", f"Error en la API ({ruta}): {e!r}")
                return self.enviar(500, respuesta("error", "Error interno del servicio de modelos", errores=[repr(e)]))

        def do_POST(self):
            ruta = urlparse(self.path).path.rstrip("/")
            if not self.autorizado():
                return
            if ruta != "/api/v1/modelos/MOD-001/prevision":
                return self.enviar(404, respuesta("error", "Recurso no encontrado", errores=[ruta]))
            try:
                peticion = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            except ValueError:
                return self.enviar(400, respuesta("error", "El cuerpo de la petición no es JSON válido"))
            faltan = [c for c in ("instante", "nivel") if c not in peticion]
            if faltan:
                return self.enviar(400, respuesta("error", "Faltan campos obligatorios", errores=faltan))
            try:
                return self.enviar(200, respuesta("ok", "Previsión del día siguiente", m.prevision(peticion)))
            except (ValueError, TypeError) as e:
                return self.enviar(400, respuesta("error", "Campos con un formato no válido", errores=[repr(e)]))
            except Exception as e:
                m.s.registro("error", f"Error en la previsión: {e!r}")
                return self.enviar(500, respuesta("error", "Error interno del servicio de modelos", errores=[repr(e)]))

    return Manejador


if __name__ == "__main__":
    Modelos().ejecutar()
