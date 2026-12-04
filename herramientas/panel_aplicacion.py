"""Pestaña «Aplicación» de los flujos del panel (la usa herramientas/panel_flujos.py).

Une la aplicación web del panel (servicios/nodered/app) con el bus del gemelo: reenvía por un WebSocket los
mensajes del bus y publica en el bus las órdenes de la aplicación, después de comprobarlas.

Acceso por rol (DD-07, DEC-26): cada aplicación inicia sesión con un usuario (lector, operador o administrador) y su
contraseña, que llegan del fichero .env. Node-RED guarda el rol de cada conexión y solo le envía lo que su rol puede
ver, y solo acepta las órdenes que su rol puede dar. Ocultar los botones en la aplicación no basta, por eso la
comprobación se hace aquí.
"""

HACIA = r'''// Reenvía a la aplicación los mensajes del bus del gemelo y guarda el último de cada tema, los últimos
// registros, los avisos del operador y del administrador (DEC-25) y las últimas 48 h del nivel, para la foto que
// recibe cada aplicación al conectarse.
const tema = msg.topic;
if (tema.startsWith("gemelo/bruto/")) return null;
let datos = msg.payload;
if (Buffer.isBuffer(datos)) datos = datos.toString();
if (typeof datos === "string") {
    try { datos = JSON.parse(datos); } catch (e) { return null; }
}
const foto = flow.get("foto", "disco") || {temas: {}, registro: [], avisos: [], historial: [], enchufado: 0, limite: null};
foto.supervision = foto.supervision || [];
if (tema === "gemelo/sistema/registro") {
    foto.registro.unshift(datos);
    foto.registro = foto.registro.slice(0, 60);
} else if (tema === "gemelo/notificaciones/operador") {
    foto.avisos.unshift(datos);
    foto.avisos = foto.avisos.slice(0, 20);
} else if (tema === "gemelo/notificaciones/administrador") {
    foto.supervision.unshift(datos);
    foto.supervision = foto.supervision.slice(0, 40);
} else if (tema === "gemelo/notificaciones/entrada") {
    // Los avisos sin repartir no se muestran: el servicio de notificaciones decide a quién van
} else if (!tema.startsWith("gemelo/sistema/latido/")) {
    foto.temas[tema] = datos;
}
const b = datos && datos.body;
if (b && tema === "gemelo/PHONE1/status/plugged") foto.enchufado = b.v === 1 ? 1 : 0;
if (b && tema === "gemelo/CHARGER1/limit/command/feedback") foto.limite = b.v;
if (b && tema === "gemelo/PHONE1/BAT1/level" && b.v !== null) {
    const h = foto.historial;
    // Si la simulación vuelve atrás en el tiempo, el histórico empieza de nuevo.
    if (h.length && Date.parse(b.ts) < Date.parse(h[h.length - 1][0])) h.length = 0;
    h.push([b.ts, b.v, foto.enchufado, foto.limite]);
    const corte = Date.parse(b.ts) - 48 * 3600e3;
    while (h.length && Date.parse(h[0][0]) < corte) h.shift();
}
flow.set("foto", foto, "disco");
if (tema === "gemelo/notificaciones/entrada") return null;

// Cada mensaje se envía solo a las conexiones con sesión cuyo rol puede verlo (DEC-26)
const soloAdmin = tema === "gemelo/sistema/registro" || tema === "gemelo/notificaciones/administrador" ||
    tema.startsWith("gemelo/sistema/estado/") || tema.startsWith("gemelo/sistema/latido/") ||
    tema === "gemelo/sistema/simulacion" || tema === "gemelo/sistema/parada";
const carga = JSON.stringify({tipo: "msg", tema: tema, datos: datos});
const sesiones = flow.get("sesiones") || {};
const salida = [];
for (const [id, s] of Object.entries(sesiones)) {
    if (soloAdmin && s.rol !== "administrador") continue;
    salida.push({payload: carga, _session: {type: "websocket", id: id}});
}
return [salida];
'''

DESDE = r'''// Órdenes de la aplicación. Cada una se comprueba y se publica en el tema que le corresponde, el mismo
// que usaba el panel anterior (lista de escritura del usuario «panel» en el bus).
let m;
try { m = JSON.parse(msg.payload); } catch (e) { return null; }
const sesion = msg._session;
const foto = flow.get("foto", "disco") || {temas: {}, registro: [], avisos: [], historial: []};
const reloj = foto.temas["gemelo/sistema/activo/latido"] || {};
const instante = reloj.instante_simulado || new Date().toISOString();
const senal = (t, v) => JSON.stringify({type: "tag", body: {t: t, v: v, q: 0, k: 0, ts: instante}});
const n = (context.get("n") || 0) + 1;
context.set("n", n);
const sufijo = String(n).padStart(4, "0");
const nota = (texto) => ({payload: JSON.stringify({tipo: "nota", texto: texto}), _session: sesion});
const responder = (obj) => ({payload: JSON.stringify(obj), _session: sesion});
const registro = (gravedad, mensaje) => ({topic: "gemelo/sistema/registro", retain: false, payload: JSON.stringify({
    instante: new Date().toISOString(), maquina: "nodered", servicio: "panel", gravedad: gravedad,
    codigo_gravedad: {error: 3, aviso: 4, info: 6}[gravedad], mensaje: mensaje})});

// --- Sesiones (DEC-26). Los tokens duran 12 h y se guardan solo en memoria: al reiniciar Node-RED hay que
// volver a entrar.
const crypto = global.get("crypto");
const ahora = Date.now();
const tokens = flow.get("tokens") || {};
const sesiones = flow.get("sesiones") || {};
for (const [k, v] of Object.entries(tokens)) if (v.caduca < ahora) delete tokens[k];
for (const [k, v] of Object.entries(sesiones)) if (!tokens[v.token]) delete sesiones[k];
const guardar = () => { flow.set("tokens", tokens); flow.set("sesiones", sesiones); };
// La foto que recibe cada rol: el lector y el operador no reciben el registro, la supervisión ni el estado de los
// servicios, que son de la administración.
const fotoPara = (rol) => {
    if (rol === "administrador") return Object.assign({tipo: "foto"}, foto, {recursos: flow.get("recursos") || null});
    const temas = {};
    for (const [k, v] of Object.entries(foto.temas || {})) {
        if (!k.startsWith("gemelo/sistema/estado/") && k !== "gemelo/sistema/simulacion") temas[k] = v;
    }
    return Object.assign({tipo: "foto"}, foto, {temas: temas, registro: [], supervision: []});
};
const iniciar = (token, t) => {
    sesiones[sesion.id] = {rol: t.rol, token: token};
    guardar();
    return [responder({tipo: "sesion", rol: t.rol, usuario: t.rol, token: token}), responder(fotoPara(t.rol))];
};

if (m.tipo === "entrar") {
    // Como mucho 5 intentos fallidos por minuto en cada conexión
    const fallos = context.get("fallos") || {};
    const f = fallos[sesion.id] || {n: 0, desde: ahora};
    if (ahora - f.desde > 60000) { f.n = 0; f.desde = ahora; }
    if (f.n >= 5) return [responder({tipo: "denegado", texto: "Demasiados intentos. Espera un minuto."}), null];
    const claves = {lector: env.get("PANEL_CLAVE_LECTOR"), operador: env.get("PANEL_CLAVE_OPERADOR"),
                    administrador: env.get("PANEL_CLAVE_ADMIN")};
    const usuario = String(m.usuario || "").trim().toLowerCase();
    const resumen = (x) => crypto.createHash("sha256").update(String(x)).digest();
    const ok = Object.prototype.hasOwnProperty.call(claves, usuario) && claves[usuario] &&
        crypto.timingSafeEqual(resumen(m.clave || ""), resumen(claves[usuario]));
    if (!ok) {
        f.n += 1;
        fallos[sesion.id] = f;
        context.set("fallos", fallos);
        return [responder({tipo: "denegado", texto: "Usuario o contraseña incorrectos."}),
                registro("aviso", "Inicio de sesión fallido en el panel (usuario «" + usuario.slice(0, 30) + "»)")];
    }
    delete fallos[sesion.id];
    context.set("fallos", fallos);
    const token = crypto.randomBytes(24).toString("hex");
    tokens[token] = {rol: usuario, caduca: ahora + 12 * 3600e3};
    return [iniciar(token, tokens[token]), registro("info", "Inicio de sesión en el panel: " + usuario)];
}
if (m.tipo === "hola") {
    // Reconexión con una sesión ya iniciada
    const t = tokens[m.token];
    if (!t) return [responder({tipo: "denegado", texto: ""}), null];
    return [iniciar(m.token, t), null];
}
const yo = sesiones[sesion.id];
if (m.tipo === "salir") {
    if (!yo) return null;
    delete tokens[yo.token];
    delete sesiones[sesion.id];
    guardar();
    return [null, registro("info", "Cierre de sesión en el panel: " + yo.rol)];
}
// Qué rol puede dar cada orden: el operador, lo útil del gemelo; el administrador, además, el control de la
// simulación y la parada del gemelo.
const PERMISOS = {riesgo: ["operador", "administrador"], respuesta: ["operador", "administrador"],
                  evento: ["operador", "administrador"], simulacion: ["administrador"], parada: ["administrador"]};
if (!yo) return [responder({tipo: "denegado", texto: "La sesión ha caducado. Vuelve a entrar."}), null];
if (!PERMISOS[m.tipo] || !PERMISOS[m.tipo].includes(yo.rol)) {
    return [nota("Tu usuario no tiene permiso para esta acción."),
            registro("aviso", "Orden «" + String(m.tipo).slice(0, 20) + "» rechazada para el rol " + yo.rol)];
}

switch (m.tipo) {
    case "parada":
        // Parada ordenada desde un único punto (DD-07, DEC-27): cada servicio del gemelo atiende el mensaje, anota
        // su parada en el registro y se cierra. El bus, el histórico, el panel y el activo siguen en marcha.
        return [nota("Orden de parada enviada."), [
            {topic: "gemelo/sistema/parada", retain: false, payload: JSON.stringify({
                id: "PAR-" + sufijo, instante: new Date().toISOString(), origen: "panel", rol: yo.rol})},
            registro("aviso", "Parada ordenada del gemelo solicitada desde el panel por el " + yo.rol)]];
    case "riesgo":
        if (![30, 90, 365].includes(m.valor)) return null;
        // Retenida para que el servicio de decisión la recupere al reiniciarse.
        return [null, {topic: "gemelo/GD/USER1/risk", payload: senal("GD.USER1.risk", m.valor), retain: true}];
    case "respuesta":
        if (!m.id || !["si", "no"].includes(m.valor)) return null;
        return [null, {topic: "gemelo/notificaciones/respuesta", retain: false,
                       payload: JSON.stringify({id: m.id, respuesta: m.valor, instante: new Date().toISOString()})}];
    case "simulacion": {
        const control = {id: "SIM-APP-" + sufijo};
        if (m.campo === "velocidad" && [1, 60, 360, 1440, 2880].includes(m.valor)) control.velocidad = m.valor;
        else if (m.campo === "pausa" && typeof m.valor === "boolean") control.pausa = m.valor;
        else return null;
        return [null, {topic: "gemelo/sistema/simulacion", payload: JSON.stringify(control), retain: false}];
    }
    case "evento": {
        // Evento del día siguiente en hora peninsular (GDB-IDS-CAL, tabla 6). Las horas antes de las 7:00
        // son de la madrugada posterior.
        const cal = foto.temas["gemelo/USER1/CAL1/events/tomorrow"];
        const actividades = ["social", "cena", "cine", "noche_fuera", "salida_corta", "dia_fuera", "gimnasio",
                             "clase", "clase_datos", "carplay"];
        const titulo = String(m.titulo || "").trim().slice(0, 60);
        if (!cal || !cal.body) return [nota("Todavía no hay calendario."), null];
        if (!titulo || !actividades.includes(m.actividad) || !/^\d{2}:\d{2}$/.test(m.inicio || "") ||
            !(m.duracion > 0 && m.duracion <= 24)) return [nota("Revisa los datos del evento."), null];
        const madrid = (d) => new Date(d.toLocaleString("en-US", {timeZone: "Europe/Madrid"}));
        const t = madrid(new Date(cal.body.ts));
        const dia = new Date(Date.UTC(t.getFullYear(), t.getMonth(), t.getDate() + (t.getHours() < 7 ? 0 : 1)));
        const [h, mi] = m.inicio.split(":").map(Number);
        let inicio = new Date(Date.UTC(dia.getUTCFullYear(), dia.getUTCMonth(), dia.getUTCDate() + (h < 7 ? 1 : 0), h, mi));
        const desfase = madrid(inicio).getTime() - new Date(inicio.toLocaleString("en-US", {timeZone: "UTC"})).getTime();
        inicio = new Date(inicio.getTime() - desfase);
        const fin = new Date(inicio.getTime() + m.duracion * 3600 * 1000);
        const v = {id: "EVT-APP-" + sufijo, inicio: inicio.toISOString(), fin: fin.toISOString(), titulo: titulo,
                   actividad: m.actividad};
        return [nota("Evento «" + titulo + "» enviado al calendario."),
                {topic: "gemelo/USER1/CAL1/event/command", payload: senal("USER1.CAL1.event.command", v), retain: false}];
    }
    default:
        return null;
}
'''

CONSULTA = r'''// Cada 10 s, si hay algún administrador conectado, se pide al histórico la CPU y la memoria de cada contenedor
// del despliegue, que guarda Telegraf (GDB-DIS 3.10, REQ-0320, DEC-27).
const sesiones = flow.get("sesiones") || {};
if (!Object.values(sesiones).some((s) => s.rol === "administrador")) return null;
const proyecto = env.get("PROYECTO") || "";
if (!/^[a-z0-9_-]+$/.test(proyecto)) return null;
const flux = 'from(bucket: "registro") |> range(start: -1m)' +
    ' |> filter(fn: (r) => r["com.docker.compose.project"] == "' + proyecto + '")' +
    ' |> filter(fn: (r) => (r._measurement == "docker_container_cpu" and r._field == "usage_percent" and r.cpu == "cpu-total")' +
    ' or (r._measurement == "docker_container_mem" and r._field == "usage"))' +
    ' |> last() |> keep(columns: ["_measurement", "com.docker.compose.service", "_value"])';
return {
    url: "http://influxdb:8086/api/v2/query?org=gemelo",
    method: "POST",
    headers: {"Authorization": "Token " + env.get("INFLUX_TOKEN"), "Content-Type": "application/json",
              "Accept": "application/csv"},
    payload: JSON.stringify({query: flux, type: "flux", dialect: {header: true, annotations: [], delimiter: ","}}),
};
'''

RECURSOS = r'''// Respuesta del histórico (CSV) con la CPU (%) y la memoria (bytes) de cada contenedor. Se envía solo a las
// conexiones del administrador y se guarda para su foto.
if (msg.statusCode !== 200 || typeof msg.payload !== "string") {
    node.warn("Consulta de recursos fallida: " + msg.statusCode);
    return null;
}
const servicios = {};
let cabecera = null;
for (const linea of msg.payload.split(/\r?\n/)) {
    if (!linea.trim()) { cabecera = null; continue; }
    const c = linea.split(",");
    if (!cabecera) { cabecera = c; continue; }
    const fila = {};
    cabecera.forEach((k, i) => { fila[k] = c[i]; });
    const nombre = fila["com.docker.compose.service"];
    if (!nombre) continue;
    servicios[nombre] = servicios[nombre] || {cpu: null, memoria: null};
    if (fila._measurement === "docker_container_cpu") servicios[nombre].cpu = Number(fila._value);
    if (fila._measurement === "docker_container_mem") servicios[nombre].memoria = Number(fila._value);
}
const total = Object.values(servicios).reduce((s, x) => s + (x.memoria || 0), 0);
const recursos = {instante: new Date().toISOString(), servicios: servicios, memoria_total: total, limite: 4 * 1024 ** 3};
flow.set("recursos", recursos);
const carga = JSON.stringify({tipo: "recursos", datos: recursos});
const salida = [];
for (const [id, s] of Object.entries(flow.get("sesiones") || {})) {
    if (s.rol === "administrador") salida.push({payload: carga, _session: {type: "websocket", id: id}});
}
return [salida];
'''


def nodos_aplicacion() -> list[dict]:
    """Nodos de la pestaña «Aplicación»."""
    return [
        {"id": "app-pestana", "type": "tab", "label": "Aplicación", "disabled": False,
         "info": "Une la aplicación web del panel (servicios/nodered/app) con el bus del gemelo mediante un WebSocket."},
        {"id": "app-ws", "type": "websocket-listener", "path": "/ws/gemelo", "wholemsg": "false"},
        {"id": "app-in-bus", "type": "mqtt in", "z": "app-pestana", "name": "gemelo/#", "topic": "gemelo/#", "qos": "1",
         "datatype": "auto-detect", "broker": "bus-gemelo", "nl": False, "rap": True, "rh": 0, "inputs": 0,
         "x": 120, "y": 80, "wires": [["app-f-hacia"]]},
        {"id": "app-f-hacia", "type": "function", "z": "app-pestana", "name": "Hacia la aplicación", "func": HACIA,
         "outputs": 1, "timeout": 0, "noerr": 0, "initialize": "", "finalize": "", "libs": [],
         "x": 340, "y": 80, "wires": [["app-ws-out"]]},
        {"id": "app-ws-out", "type": "websocket out", "z": "app-pestana", "name": "Aplicación", "server": "app-ws",
         "client": "", "x": 600, "y": 80, "wires": []},
        {"id": "app-ws-in", "type": "websocket in", "z": "app-pestana", "name": "Aplicación", "server": "app-ws",
         "client": "", "x": 120, "y": 180, "wires": [["app-f-desde"]]},
        {"id": "app-f-desde", "type": "function", "z": "app-pestana", "name": "Desde la aplicación", "func": DESDE,
         "outputs": 2, "timeout": 0, "noerr": 0, "initialize": "", "finalize": "", "libs": [],
         "x": 340, "y": 180, "wires": [["app-ws-out"], ["app-out-bus"]]},
        {"id": "app-recursos-cada", "type": "inject", "z": "app-pestana", "name": "Cada 10 s", "props": [],
         "repeat": "10", "crontab": "", "once": True, "onceDelay": "5", "topic": "", "x": 120, "y": 280,
         "wires": [["app-f-consulta"]]},
        {"id": "app-f-consulta", "type": "function", "z": "app-pestana", "name": "Consulta de recursos", "func": CONSULTA,
         "outputs": 1, "timeout": 0, "noerr": 0, "initialize": "", "finalize": "", "libs": [],
         "x": 320, "y": 280, "wires": [["app-http-influx"]]},
        {"id": "app-http-influx", "type": "http request", "z": "app-pestana", "name": "Histórico (InfluxDB)",
         "method": "use", "ret": "txt", "paytoqs": "ignore", "url": "", "tls": "", "persist": False, "proxy": "",
         "insecureHTTPParser": False, "authType": "", "senderr": False, "headers": [], "x": 530, "y": 280,
         "wires": [["app-f-recursos"]]},
        {"id": "app-f-recursos", "type": "function", "z": "app-pestana", "name": "Recursos para el administrador",
         "func": RECURSOS, "outputs": 1, "timeout": 0, "noerr": 0, "initialize": "", "finalize": "", "libs": [],
         "x": 760, "y": 280, "wires": [["app-ws-out"]]},
        {"id": "app-out-bus", "type": "mqtt out", "z": "app-pestana", "name": "Órdenes de la aplicación", "topic": "",
         "qos": "1", "retain": "", "respTopic": "", "contentType": "", "userProps": "", "correl": "", "expiry": "",
         "broker": "bus-gemelo", "x": 620, "y": 200, "wires": []},
    ]
