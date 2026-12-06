"""Pruebas de aceptación con el gemelo desplegado en el entorno de desarrollo y el activo simulado.

Comprueba los requisitos que se verifican en el «Laboratorio» (sistema desplegado con el activo simulado) y que no
cubren las pruebas automáticas de pytest. El script se conecta a los dos buses como un cliente más, con TLS y con
las credenciales del .env, y observa el gemelo en funcionamiento:

    A. Seguridad del bus: conexiones sin credenciales, con una clave incorrecta o sin TLS (REQ-0270), y
       publicaciones en la orden de límite desde un cliente sin permiso (también REQ-0270, DEC-36).
    B. 30 días simulados en funcionamiento normal a la velocidad máxima: periodo de las señales (REQ-0010),
       confirmación de cada orden (REQ-0020, DEC-36), orden igual a la decisión (REQ-0070), previsión desde las 18:00
       (REQ-0110), velocidad máxima (REQ-0190), mismas decisiones que la simulación por lotes (REQ-0200), formato de
       todos los mensajes (REQ-0250), tiempo de la orden (REQ-0300) y memoria (REQ-0320).
    C. Fallos: servicio de decisión detenido durante una noche (REQ-0040 y REQ-0260) y arranque, parada y caída de
       un servicio en el registro (REQ-0220).
    D. Velocidad mínima: tiempo real (REQ-0190).

Antes de empezar borra los datos del entorno de desarrollo y lo arranca de cero (docker compose down -v), para que
el año simulado empiece el 16/11/2026, igual que la simulación por lotes con la que se compara.

Uso (desde la carpeta Gemelo_Bateria, con Docker en marcha): .venv/Scripts/python -m pruebas.aceptacion
Guarda el resultado en data/pruebas/aceptacion_<fecha>.md. Tarda unos 25 minutos.
"""
from __future__ import annotations

import csv
import io
import json
import re
import ssl
import subprocess
import tempfile
import threading
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import paho.mqtt.client as mqtt
from paho.mqtt.reasoncodes import ReasonCode

from gemelo import senales as S

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = RAIZ / "data" / "pruebas"
PROYECTO = "gdb-desarrollo"
COMPOSE = ["docker", "compose", "-p", PROYECTO, "-f", "docker-compose.yml", "-f", "docker-compose.desarrollo.yml"]
BUS_GEMELO, BUS_ACTIVO = 1883, 1884
ZONA = ZoneInfo("Europe/Madrid")
DIAS_B = 30
SENALES_ACTIVO = [S.LEVEL, S.TEMPERATURE, S.SOH, S.PLUGGED, S.SLEEP]
TS = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")
K_VALIDOS = {S.K_OK, S.K_NO_INICIALIZADO, S.K_FALLO_SENSOR, S.K_RANGO_SUP, S.K_RANGO_INF, S.K_INCOMPATIBLE}

resultados: list[dict] = []
notas: list[str] = []


def anotar(req: str, cumple: bool, detalle: str) -> None:
    resultados.append({"req": req, "cumple": bool(cumple), "detalle": detalle})
    print(f"  {req}: {'CUMPLE' if bool(cumple) else 'NO CUMPLE'} · {detalle}", flush=True)


def leer_env() -> dict:
    """Variables del .env. Las claves se pasan directamente a las conexiones y no se muestran."""
    texto = (RAIZ / ".env").read_text(encoding="utf-8")
    return dict(l.split("=", 1) for l in texto.splitlines() if re.match(r"^[A-Z_]+=", l))


def docker(*args: str, comprobar: bool = True) -> str:
    r = subprocess.run(list(args), cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if comprobar and r.returncode != 0:
        raise RuntimeError(f"{' '.join(args[:4])}: {r.stderr[-400:]}")
    return r.stdout


def local(ts: str) -> datetime:
    return S.leer_iso(ts).astimezone(ZONA).replace(tzinfo=None)


# --- Conexiones -------------------------------------------------------------------------------------------------
def cliente(puerto: int, usuario: str | None, clave: str | None, ident: str, ca: str | None) -> mqtt.Client:
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=ident, protocol=mqtt.MQTTv5)
    if usuario is not None:
        c.username_pw_set(usuario, clave)
    if ca:
        c.tls_set(ca_certs=ca, tls_version=ssl.PROTOCOL_TLS_CLIENT)
    return c


def intentar(puerto: int, usuario: str | None, clave: str | None, ca: str | None) -> tuple[bool, str]:
    """Intenta conectarse y devuelve si lo consigue y el motivo."""
    c = cliente(puerto, usuario, clave, f"aceptacion-intento-{time.monotonic_ns()}", ca)
    hecho, estado = threading.Event(), {}

    def al_conectar(_c, _u, _f, rc, _p):
        estado["rc"] = rc
        hecho.set()
    c.on_connect = al_conectar
    try:
        c.connect("localhost", puerto, keepalive=10)
    except (OSError, ssl.SSLError) as e:
        return False, f"conexión cortada ({type(e).__name__})"
    c.loop_start()
    hecho.wait(5)
    c.loop_stop()
    c.disconnect()
    if "rc" not in estado:
        return False, "sin respuesta del bus"
    rc = estado["rc"]
    return (not rc.is_failure), str(rc)


class Grabador:
    """Recibe todo el bus del gemelo y guarda cada mensaje con su hora real de llegada."""

    def __init__(self, env: dict, ca: str):
        self.mensajes: list[tuple[float, str, bytes]] = []
        self.cerrojo = threading.Lock()
        self.c = cliente(BUS_GEMELO, "panel", env["CLAVE_GEMELO_PANEL"], "aceptacion", ca)
        self.c.on_connect = lambda c, *_: c.subscribe("gemelo/#", qos=1)
        self.c.on_message = self.recibir
        self.publicaciones: dict[int, ReasonCode] = {}
        self.c.on_publish = lambda _c, _u, mid, rc, _p: self.publicaciones.__setitem__(mid, rc)
        self.c.connect("localhost", BUS_GEMELO)
        self.c.loop_start()

    def recibir(self, _c, _u, msg) -> None:
        with self.cerrojo:
            self.mensajes.append((time.time(), msg.topic, msg.payload))

    def copia(self, desde: float = 0.0) -> list[tuple[float, str, bytes]]:
        with self.cerrojo:
            return [m for m in self.mensajes if m[0] >= desde]

    def reloj(self) -> datetime | None:
        """Último instante simulado del latido del activo."""
        with self.cerrojo:
            for t, tema, carga in reversed(self.mensajes):
                if tema == "gemelo/sistema/activo/latido":
                    return local(json.loads(carga)["instante_simulado"])
        return None

    def control(self, **campos) -> None:
        self.c.publish("gemelo/sistema/simulacion", json.dumps({"id": f"ACE-{int(time.time())}"} | campos), qos=1)

    def esperar_reloj(self, hasta: datetime, limite_s: float) -> bool:
        fin = time.time() + limite_s
        while time.time() < fin:
            r = self.reloj()
            if r and r >= hasta:
                return True
            time.sleep(1)
        return False


def senales(mensajes, nombre: str) -> list[tuple[float, dict]]:
    tema = S.tema(nombre)
    return [(t, S.leer_senal(c)) for t, x, c in mensajes if x == tema and S.leer_senal(c)]


def influx(env: dict, flux: str) -> list[dict]:
    pet = urllib.request.Request("http://127.0.0.1:8086/api/v2/query?org=gemelo", data=flux.encode(), method="POST",
                                 headers={"Authorization": f"Token {env['INFLUX_TOKEN']}",
                                          "Content-Type": "application/vnd.flux", "Accept": "application/csv"})
    with urllib.request.urlopen(pet, timeout=30) as r:
        texto = r.read().decode()
    filas = [f for f in csv.reader(io.StringIO(texto)) if f]
    if not filas:
        return []
    cabecera = filas[0]
    return [dict(zip(cabecera, f)) for f in filas[1:] if f != cabecera]


def memoria_total() -> float:
    """Memoria usada por los contenedores del entorno de desarrollo, en MiB."""
    total = 0.0
    for linea in docker("docker", "stats", "--no-stream", "--format", "{{.Name}};{{.MemUsage}}").splitlines():
        nombre, uso = linea.split(";")
        if nombre.startswith(PROYECTO):
            m = re.match(r"([\d.]+)\s*([KMG]i?B)", uso.split("/")[0].strip())
            if m:
                total += float(m[1]) * {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024, "kB": 1 / 1000, "MB": 1, "GB": 1000}[m[2]]
    return total


# --- Fases ------------------------------------------------------------------------------------------------------
def fase_a(env: dict, ca: str, g: Grabador) -> None:
    print("A. Seguridad del bus", flush=True)
    casos = [("bus del gemelo sin credenciales", BUS_GEMELO, None, None, ca),
             ("bus del activo sin credenciales", BUS_ACTIVO, None, None, ca),
             ("bus del gemelo con una clave incorrecta", BUS_GEMELO, "panel", "clave-incorrecta", ca),
             ("bus del activo con una clave incorrecta", BUS_ACTIVO, "simulador", "clave-incorrecta", ca),
             ("bus del gemelo sin TLS", BUS_GEMELO, "panel", env["CLAVE_GEMELO_PANEL"], None),
             ("bus del activo sin TLS", BUS_ACTIVO, "simulador", env["CLAVE_ACTIVO_SIMULADOR"], None)]
    rechazos = []
    for nombre, puerto, u, c, tls in casos:
        ok, motivo = intentar(puerto, u, c, tls)
        rechazos.append((nombre, not ok, motivo))
    control, motivo_control = intentar(BUS_GEMELO, "panel", env["CLAVE_GEMELO_PANEL"], ca)
    todos = all(r for _, r, _ in rechazos)
    anotar("REQ-0270", todos and control, "; ".join(f"{n}: {'rechazada' if r else 'ACEPTADA'} ({m})" for n, r, m in rechazos)
           + f"; con las credenciales correctas y TLS: {'aceptada' if control else 'rechazada'}")

    # Orden de límite publicada por el panel (bus del gemelo) y por el simulador (bus del activo): las dos se rechazan
    desde = time.time()
    info = g.c.publish(S.tema(S.COMMAND), S.senal(S.COMMAND, 87, ts=S.ahora_utc()), qos=1)
    info.wait_for_publish(5)
    sim = cliente(BUS_ACTIVO, "simulador", env["CLAVE_ACTIVO_SIMULADOR"], "aceptacion-simulador", ca)
    recibidas_activo = []
    sim.on_connect = lambda c, *_: c.subscribe("activo/CHARGER1/orden", qos=1)
    sim.on_message = lambda _c, _u, m: recibidas_activo.append(m.payload)
    codigos_activo = {}
    sim.on_publish = lambda _c, _u, mid, rc, _p: codigos_activo.__setitem__(mid, rc)
    sim.connect("localhost", BUS_ACTIVO)
    sim.loop_start()
    time.sleep(2)
    recibidas_activo.clear()  # la orden retenida que ya hubiera
    info_a = sim.publish("activo/CHARGER1/orden", json.dumps({"id": "ACE-87", "limite": 87, "instante": S.ahora_utc()}), qos=1)
    info_a.wait_for_publish(5)
    time.sleep(5)
    sim.loop_stop()
    sim.disconnect()
    llegaron = [s for _, s in senales(g.copia(desde), S.COMMAND) if s["v"] == 87]
    llegaron_a = [x for x in recibidas_activo if b'"ACE-87"' in x]
    rc_g, rc_a = g.publicaciones.get(info.mid), codigos_activo.get(info_a.mid)
    anotar("REQ-0270", not llegaron and not llegaron_a,
           f"orden de 87 % publicada por el panel en el bus del gemelo: {'entregada' if llegaron else 'no entregada'} "
           f"(respuesta del bus: {rc_g}); orden publicada por el simulador en el bus del activo: "
           f"{'entregada' if llegaron_a else 'no entregada'} (respuesta del bus: {rc_a})")


def fase_b(env: dict, g: Grabador) -> tuple[datetime, datetime]:
    print(f"B. {DIAS_B} días simulados en funcionamiento normal", flush=True)
    g.control(velocidad=2880, pausa=False)
    for _ in range(60):  # el latido del activo llega cada 10 s
        if g.reloj():
            break
        time.sleep(1)
    inicio_real, inicio_sim = time.time(), g.reloj()
    hasta = datetime.combine(inicio_sim.date() + timedelta(days=DIAS_B + 1), datetime.min.time())
    memorias = []
    fin = time.time() + DIAS_B * 30 * 2.5
    while time.time() < fin and (g.reloj() or inicio_sim) < hasta:
        memorias.append(memoria_total())
        time.sleep(15)
    fin_sim, fin_real = g.reloj(), time.time()
    msgs = g.copia(inicio_real)

    # REQ-0010: 96 medidas al día de cada señal del activo, separadas 15 minutos
    dias = [inicio_sim.date() + timedelta(days=i) for i in range(1, (fin_sim.date() - inicio_sim.date()).days)]
    detalle, ok = [], True
    for n in SENALES_ACTIVO:
        instantes = sorted({local(s["ts"]) for _, s in senales(msgs, n)})
        cuentas = [sum(1 for x in instantes if x.date() == d) for d in dias]
        saltos = [b - a for a, b in zip(instantes, instantes[1:]) if dias[0] <= a.date() <= dias[-1]]
        bien = all(c == 96 for c in cuentas) and all(s == timedelta(minutes=15) for s in saltos)
        ok &= bien
        detalle.append(f"{n}: {min(cuentas)}-{max(cuentas)} al día, {sum(s != timedelta(minutes=15) for s in saltos)} saltos distintos de 15 min")
    anotar("REQ-0010", ok, f"{len(dias)} días completos. " + "; ".join(detalle))

    # REQ-0250: formato de todas las señales del bus
    temas = [m for m in msgs if m[1].startswith(("gemelo/PHONE1/", "gemelo/CHARGER1/", "gemelo/USER1/", "gemelo/GD/"))]
    malos = []
    for _, tema, carga in temas:
        b = S.leer_senal(carga)
        if not b or not TS.match(str(b["ts"])) or b["q"] not in (0, 1) or b["k"] not in K_VALIDOS or S.tema(b["t"]) != tema:
            malos.append(tema)
    anotar("REQ-0250", not malos and len(temas) > 0, f"{len(temas)} señales comprobadas en {len({t for _, t, _ in temas})} "
           f"temas; {len(malos)} con un formato distinto del de la especificación de interfaces")

    # Decisiones, órdenes y confirmaciones
    recs = [(t, s["v"]) for t, s in senales(msgs, S.RECOMMENDATION)]
    decisiones = [(t, v) for t, v in recs if v["tipo"] == "decision"]
    ordenes = senales(msgs, S.COMMAND)
    confirmaciones = senales(msgs, S.FEEDBACK)
    niveles = senales(msgs, S.LEVEL)

    # REQ-0070: cada decisión va seguida de una orden con el mismo límite
    sin_orden = 0
    for t, v in decisiones:
        siguientes = [o for to, o in ordenes if t - 1 <= to <= t + 10]
        sin_orden += not any(o["v"] == v["limite"] for o in siguientes)
    anotar("REQ-0070", sin_orden == 0 and decisiones, f"{len(decisiones)} decisiones y {len(ordenes)} órdenes; "
           f"{sin_orden} decisiones sin una orden con su límite")

    # REQ-0020: cada orden se confirma con el mismo límite antes de la medida del paso siguiente
    tarde = 0
    for to, o in ordenes:
        siguiente = next((tn for tn, n in niveles if tn > to and local(n["ts"]) > local(o["ts"])), float("inf"))
        tarde += not any(o["v"] == c["v"] and to <= tc <= siguiente for tc, c in confirmaciones)
    anotar("REQ-0020", tarde == 0 and ordenes, f"{len(ordenes)} órdenes; {tarde} sin confirmación con el mismo límite "
           f"antes de la medida siguiente")

    # REQ-0300: tiempo desde la medida en la que se detecta la conexión nocturna hasta la orden
    tiempos = []
    for to, o in ordenes:
        llegada = [t for t, x, c in msgs if x.startswith("gemelo/PHONE1/") and t <= to and S.leer_senal(c)
                   and S.leer_senal(c)["ts"] == o["ts"]]
        if llegada:
            tiempos.append(to - max(llegada))
    anotar("REQ-0300", len(tiempos) >= 30 and max(tiempos) < 5,
           f"{len(tiempos)} noches; tiempo máximo {max(tiempos):.2f} s, medio {sum(tiempos) / len(tiempos):.2f} s" if tiempos
           else "no se midió ninguna noche")

    # REQ-0110: la primera previsión de cada noche se publica a partir de las 18:00 de la tarde anterior
    previsiones = {}
    for _, s in senales(msgs, S.RECOMMENDATION):
        if s["v"]["tipo"] == "prevision":
            previsiones.setdefault(s["v"]["para_dia"], local(s["ts"]))
    noches = [v["para_dia"] for _, v in decisiones]
    bien = [d for d in noches if d in previsiones and previsiones[d].hour >= 18
            and previsiones[d].date() == date.fromisoformat(d) - timedelta(days=1)]
    anotar("REQ-0110", len(bien) >= len(noches) - 1 and noches,
           f"{len(bien)} de {len(noches)} noches con la primera previsión publicada desde las 18:00 de la tarde anterior "
           f"(hora más temprana: {min((p.time() for p in previsiones.values()), default='-')})")

    # REQ-0190 (velocidad máxima): duración real de un día simulado
    dias_sim = (fin_sim - inicio_sim) / timedelta(days=1)
    seg_dia = (fin_real - inicio_real) / dias_sim
    anotar("REQ-0190 (máxima)", abs(seg_dia - 30) <= 3, f"{dias_sim:.1f} días simulados en {(fin_real - inicio_real) / 60:.1f} min: "
           f"{seg_dia:.1f} s por día (30 s ± 10 %), con las esperas de las órdenes nocturnas incluidas")

    # REQ-0320: memoria total de los contenedores
    anotar("REQ-0320", max(memorias) < 4096, f"{len(memorias)} medidas cada 15 s; máximo {max(memorias) / 1024:.2f} GB, "
           f"medio {sum(memorias) / len(memorias) / 1024:.2f} GB (límite 4 GB)")

    # REQ-0200: las mismas decisiones que la simulación por lotes con el mismo año de uso y la misma batería
    from gemelo.politica import GemeloPorLotes
    from sim.generar_uso import leer_uso, ruta_uso
    from sim.simulador import simular
    datos = leer_uso(ruta_uso(int(env.get("SEMILLA_USO") or 0))).recortar((fin_sim.date() - date(2026, 11, 16)).days + 1)
    lotes = GemeloPorLotes(90)
    simular(datos, lotes, seed_unidad=int(env.get("SEED_UNIDAD") or 1234), observador=lotes.observar)
    por_lotes = {x["dia"].isoformat(): x["limite"] for x in lotes.registro}
    vivas = {v["para_dia"]: v["limite"] for _, v in decisiones}
    comunes = sorted(set(vivas) & set(por_lotes))
    distintas = [(d, vivas[d], por_lotes[d]) for d in comunes if vivas[d] != por_lotes[d]]
    anotar("REQ-0200", bool(comunes) and not distintas,
           f"{len(comunes)} noches comparadas; {len(distintas)} con un límite distinto"
           + (": " + ", ".join(f"{d} ({a} % frente a {b} %)" for d, a, b in distintas[:8]) if distintas else ""))
    return inicio_sim, fin_sim


def fase_c(env: dict, g: Grabador) -> None:
    print("C. Fallos", flush=True)
    # REQ-0040 y REQ-0260: servicio de decisión detenido durante una noche. Se para de día, antes de la conexión
    fin = time.time() + 60
    while time.time() < fin and not 8 <= (g.reloj() or datetime.min).hour < 18:
        time.sleep(0.5)
    docker(*COMPOSE, "stop", "decision")
    parada_real = time.time()
    desde_sim = g.reloj()
    noche_hasta = datetime.combine(desde_sim.date() + timedelta(days=1), datetime.min.time()) + timedelta(hours=9)
    if desde_sim.hour < 7:
        noche_hasta -= timedelta(days=1)
    g.esperar_reloj(noche_hasta, 120)
    hasta_sim = g.reloj()
    docker(*COMPOSE, "start", "decision")
    msgs = g.copia(parada_real)
    ordenes = senales(msgs, S.COMMAND)
    confirm = [s["v"] for _, s in senales(msgs, S.FEEDBACK)]
    enchufado = {s["ts"]: s["v"] for _, s in senales(msgs, S.PLUGGED)}
    dormir = {s["ts"]: s["v"] for _, s in senales(msgs, S.SLEEP)}
    niveles_noche = [s["v"] for _, s in senales(msgs, S.LEVEL) if enchufado.get(s["ts"]) == 1 and dormir.get(s["ts"]) == 1]
    anotar("REQ-0040", not ordenes and max(niveles_noche, default=0) >= 99,
           f"decisión detenida de {desde_sim:%d/%m %H:%M} a {hasta_sim:%d/%m %H:%M} (simulado); órdenes del gemelo: "
           f"{len(ordenes)}; límite confirmado por el cargador: {confirm}; nivel máximo de la carga nocturna: "
           f"{max(niveles_noche, default=0):.1f} %")
    filas = influx(env, f'from(bucket: "gemelo") |> range(start: {desde_sim.replace(tzinfo=ZONA).isoformat()}, '
                        f'stop: {hasta_sim.replace(tzinfo=ZONA).isoformat()}) |> filter(fn: (r) => r._measurement == '
                        f'"senal" and r.senal == "PHONE1.BAT1.level" and r._field == "v") |> count()')
    guardadas = sum(int(f["_value"]) for f in filas)
    esperadas = int((hasta_sim - desde_sim) / timedelta(minutes=15))
    anotar("REQ-0260", guardadas >= esperadas - 1, f"con el servicio de decisión detenido, el histórico guardó {guardadas} "
           f"medidas del nivel de unas {esperadas} esperadas")

    # REQ-0220: arranque, parada y caída de un servicio en el registro
    servicio = "notificaciones"
    t0 = datetime.now(timezone.utc) - timedelta(seconds=2)
    docker(*COMPOSE, "stop", servicio)
    docker(*COMPOSE, "start", servicio)
    time.sleep(5)
    docker("docker", "kill", f"{PROYECTO}-{servicio}-1")
    time.sleep(5)
    docker(*COMPOSE, "start", servicio)
    time.sleep(10)
    rango = f'range(start: {t0.isoformat().replace("+00:00", "Z")})'
    registro = influx(env, f'from(bucket: "registro") |> {rango} |> filter(fn: (r) => r._measurement == "registro" '
                           f'and r.servicio == "{servicio}" and r._field == "mensaje") |> keep(columns: ["_time", "_value"])')
    estados = influx(env, f'from(bucket: "registro") |> {rango} |> filter(fn: (r) => r._measurement == "sistema" and '
                          f'r.tema == "gemelo/sistema/estado/{servicio}") |> keep(columns: ["_time", "_value"])')
    mensajes = [f["_value"] for f in registro]
    caidas = [f for f in estados if "caido" in f["_value"]]
    arranques = sum("Arranque" in m for m in mensajes)
    paradas = sum("Parada" in m for m in mensajes)
    anotar("REQ-0220", arranques >= 2 and paradas >= 1 and len(caidas) >= 1,
           f"registro de «{servicio}» tras parar, arrancar, forzar su caída y volver a arrancar: {arranques} arranques, "
           f"{paradas} paradas y {len(caidas)} caídas (último aviso del bus)")


def fase_d(g: Grabador) -> None:
    """A la velocidad mínima (tiempo real), cada paso de 15 minutos simulados dura 15 minutos reales. Se mide el
    tiempo entre dos medidas seguidas del nivel, después de la primera medida con la velocidad nueva."""
    print("D. Velocidad mínima (unos 30 minutos)", flush=True)
    g.control(velocidad=1)
    desde = time.time() + 1
    llegadas: list[float] = []
    fin = time.time() + 40 * 60
    while time.time() < fin and len(llegadas) < 2:
        llegadas = [t for t, _ in senales(g.copia(desde), S.LEVEL)]
        time.sleep(1)
    g.control(velocidad=2880)
    if len(llegadas) < 2:
        anotar("REQ-0190 (mínima)", False, "no llegaron dos medidas seguidas en 40 minutos")
        return
    paso = llegadas[1] - llegadas[0]
    anotar("REQ-0190 (mínima)", abs(paso - 900) <= 90, f"a velocidad 1, un paso de 15 minutos simulados duró "
           f"{paso / 60:.2f} minutos reales (15 ± 10 %)")


def main() -> None:
    import sys
    fases = sys.argv[1] if len(sys.argv) > 1 else "ABCD"  # «CD»: solo esas fases, con el despliegue en marcha
    env = leer_env()
    CARPETA.mkdir(parents=True, exist_ok=True)
    inicio = datetime.now()
    inicio_sim = fin_sim = None
    if "B" in fases:
        print("Entorno de desarrollo de cero (down -v y up)", flush=True)
        docker(*COMPOSE, "down", "-v")
        docker(*COMPOSE, "up", "-d", "--build", "--wait")
    with tempfile.TemporaryDirectory() as tmp:
        ca = str(Path(tmp) / "ca.crt")
        docker(*COMPOSE, "cp", "mosquitto:/mosquitto/certs/ca.crt", ca)
        g = Grabador(env, ca)
        for _ in range(60):  # el latido del activo, con el reloj simulado, llega cada 10 s
            if g.reloj():
                break
            time.sleep(1)
        if "A" in fases:
            fase_a(env, ca, g)
        if "B" in fases:
            inicio_sim, fin_sim = fase_b(env, g)
        if "C" in fases:
            fase_c(env, g)
        if "D" in fases:
            fase_d(g)
        g.c.loop_stop()
        g.c.disconnect()
    version = docker("git", "rev-parse", "--short", "HEAD").strip()
    cambios = docker("git", "status", "--porcelain").strip()
    texto = [f"# Pruebas de aceptación en el entorno de desarrollo ({inicio:%d/%m/%Y %H:%M})", "",
             f"Versión del código: {version}{' con cambios sin confirmar' if cambios else ''}. Fases: {fases}. "
             + (f"Activo simulado del {inicio_sim:%d/%m/%Y} al {fin_sim:%d/%m/%Y} en la fase B. " if inicio_sim else "")
             + f"Duración total: "
             f"{(datetime.now() - inicio).total_seconds() / 60:.0f} min.", "",
             "| Requisito | Resultado | Detalle |", "|---|---|---|"]
    texto += [f"| {r['req']} | {'Cumple' if r['cumple'] else 'No cumple'} | {r['detalle']} |" for r in resultados]
    ruta = CARPETA / f"aceptacion_{inicio:%Y%m%d-%H%M}{'' if fases == 'ABCD' else '_' + fases}.md"
    ruta.write_text("\n".join(texto + [""] + notas) + "\n", encoding="utf-8", newline="\n")
    print(f"\n{sum(r['cumple'] for r in resultados)} de {len(resultados)} comprobaciones cumplen. Guardado en {ruta.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
