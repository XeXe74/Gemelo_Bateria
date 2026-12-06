"""Pestaña «Aplicación» de los flujos del panel (la usa herramientas/panel_flujos.py).

Une la aplicación web del panel (servicios/nodered/app) con el bus del gemelo: reenvía por un WebSocket los
mensajes del bus y publica en el bus las órdenes de la aplicación, después de comprobarlas.

Acceso por rol (DD-07, DEC-26): cada aplicación inicia sesión con un usuario (lector, operador o administrador) y su
contraseña, que llegan del fichero .env. Node-RED guarda el rol de cada conexión y solo le envía lo que su rol puede
ver, y solo acepta las órdenes que su rol puede dar. Ocultar los botones en la aplicación no basta, por eso la
comprobación se hace aquí.

Histórico (REQ-0100, DEC-29): cualquier rol puede pedir el nivel, el límite, la salud y las decisiones de un
intervalo del periodo simulado, que Node-RED consulta al histórico (InfluxDB) y devuelve solo a quien lo pidió.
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
                  evento: ["operador", "administrador"], simulacion: ["administrador"], parada: ["administrador"],
                  historico: ["lector", "operador", "administrador"]};
if (!yo) return [responder({tipo: "denegado", texto: "La sesión ha caducado. Vuelve a entrar."}), null];
if (!PERMISOS[m.tipo] || !PERMISOS[m.tipo].includes(yo.rol)) {
    return [nota("Tu usuario no tiene permiso para esta acción."),
            registro("aviso", "Orden «" + String(m.tipo).slice(0, 20) + "» rechazada para el rol " + yo.rol)];
}

switch (m.tipo) {
    case "historico": {
        // Histórico de cualquier intervalo del periodo simulado (REQ-0100, DEC-29): nivel de carga, límite
        // aplicado, salud y decisiones, que se piden al histórico. Sin «desde», el intervalo empieza en el primer
        // dato guardado. El final no pasa del instante simulado actual.
        const ahoraSim = Date.parse(instante);
        const fin = Math.min(m.hasta ? Date.parse(m.hasta) : ahoraSim, ahoraSim + 3600e3);
        const ini = m.desde ? Date.parse(m.desde) : null;
        const error = (texto) => [responder({tipo: "historico", peticion: Number(m.peticion) || 0, error: texto}), null];
        if (!(fin > 0) || (m.desde && !(ini > 0 && ini < fin))) return error("El intervalo no es válido.");
        if (ini && fin - ini > 400 * 86400e3) return error("El intervalo no puede pasar de 400 días.");
        const iso = (t) => new Date(t).toISOString();
        const flux = [
            'hasta = time(v: "' + iso(fin) + '")',
            'primero = (from(bucket: "gemelo") |> range(start: 2000-01-01T00:00:00Z, stop: hasta)' +
            ' |> filter(fn: (r) => r.senal == "PHONE1.BAT1.level" and r._field == "v") |> first()' +
            ' |> findRecord(fn: (key) => true, idx: 0))._time',
            'desde = ' + (ini ? 'time(v: "' + iso(ini) + '")' : 'primero'),
            // Unos 240 puntos por gráfica: el paso es un múltiplo de 15 min, el periodo de las señales
            'paso = duration(v: (int(v: hasta) - int(v: desde)) / 240 / 900000000000 * 900000000000 + 900000000000)',
            'datos = from(bucket: "gemelo") |> range(start: desde, stop: hasta)',
            'nivel = datos |> filter(fn: (r) => r.senal == "PHONE1.BAT1.level" and r._field == "v")',
            'union(tables: [',
            '  nivel |> first() |> set(key: "serie", value: "primero"),',
            '  nivel |> aggregateWindow(every: paso, fn: min, createEmpty: false) |> set(key: "serie", value: "nmin"),',
            '  nivel |> aggregateWindow(every: paso, fn: max, createEmpty: false) |> set(key: "serie", value: "nmax"),',
            '  datos |> filter(fn: (r) => r.senal == "CHARGER1.limit.command.feedback" and r._field == "v")' +
            ' |> set(key: "serie", value: "limite"),',
            '  datos |> filter(fn: (r) => r.senal == "PHONE1.BAT1.soh" and r._field == "v")' +
            ' |> aggregateWindow(every: paso, fn: last, createEmpty: false) |> set(key: "serie", value: "soh"),',
            ']) |> keep(columns: ["_time", "_value", "serie"]) |> group() |> yield(name: "numeros")',
            // Las decisiones de cada noche, sin las previsiones de las 18:00, y la salud estimada
            // El map separa el filtro del campo del de su contenido: unidos, InfluxDB los aplica también a los
            // campos numéricos y falla
            'datos |> filter(fn: (r) => r._field == "valor" and (r.senal == "GD.PHONE1.BAT1.soh_estimate" or' +
            ' r.senal == "GD.PHONE1.recommendation")) |> map(fn: (r) => ({r with _value: string(v: r._value)}))' +
            ' |> filter(fn: (r) => r.senal == "GD.PHONE1.BAT1.soh_estimate" or r._value =~ /"tipo":"decision"/)' +
            ' |> keep(columns: ["_time", "_value", "senal"]) |> group() |> yield(name: "textos")',
        ].join("\n");
        return [null, null, {
            url: "http://influxdb:8086/api/v2/query?org=gemelo", method: "POST",
            headers: {"Authorization": "Token " + env.get("INFLUX_TOKEN"), "Content-Type": "application/json",
                      "Accept": "application/csv"},
            payload: JSON.stringify({query: flux, type: "flux", dialect: {header: true, annotations: [], delimiter: ","}}),
            _session: sesion, peticion: Number(m.peticion) || 0, intervalo: {desde: ini ? iso(ini) : null, hasta: iso(fin)}}];
    }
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
// Telegraf los mide cada 30 s (DEC-30): en los últimos 2 minutos siempre hay alguno
const flux = 'from(bucket: "registro") |> range(start: -2m)' +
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

HISTORICO = r'''// Respuesta del histórico para el intervalo que pidió una aplicación (REQ-0100, DEC-29). Llega en CSV con dos
// resultados: los números (nivel mínimo y máximo de cada paso, límite aplicado y salud que muestra el móvil) y los
// textos JSON (salud estimada y decisiones), que llevan comas y comillas. Se resume y se envía solo a esa conexión.
const responder = (obj) => ({payload: JSON.stringify(Object.assign({tipo: "historico", peticion: msg.peticion}, obj)),
                             _session: msg._session});
if (msg.statusCode !== 200 || typeof msg.payload !== "string") {
    // Sin ningún dato del nivel, la consulta del primer dato falla: no hay histórico todavía
    return responder({error: "No hay datos del histórico en ese intervalo."});
}
// Lectura de CSV con campos entre comillas (RFC 4180)
const filas = [];
let fila = [], campo = "", comillas = false;
const texto = msg.payload;
for (let i = 0; i < texto.length; i++) {
    const c = texto[i];
    if (comillas) {
        if (c === '"' && texto[i + 1] === '"') { campo += '"'; i++; }
        else if (c === '"') comillas = false;
        else campo += c;
    } else if (c === '"') comillas = true;
    else if (c === ",") { fila.push(campo); campo = ""; }
    else if (c === "\n" || c === "\r") {
        if (c === "\r" && texto[i + 1] === "\n") i++;
        fila.push(campo); filas.push(fila); fila = []; campo = "";
    } else campo += c;
}
if (campo || fila.length) { fila.push(campo); filas.push(fila); }

const nivel = {}, limite = [], soh = [], salud = [], decisiones = {};
let primero = null;  // primer dato del nivel en el intervalo
let cabecera = null;
for (const f of filas) {
    if (f.length === 1 && !f[0]) { cabecera = null; continue; }
    if (!cabecera) { cabecera = f; continue; }
    const r = {};
    cabecera.forEach((k, i) => { r[k] = f[i]; });
    const t = r._time;
    if (r.serie === "primero") primero = t;
    else if (r.serie === "nmin" || r.serie === "nmax") {
        nivel[t] = nivel[t] || [t, null, null];
        nivel[t][r.serie === "nmin" ? 1 : 2] = Number(r._value);
    } else if (r.serie === "limite") limite.push([t, Number(r._value)]);
    else if (r.serie === "soh") soh.push([t, Number(r._value)]);
    else if (r.senal) {
        let v;
        try { v = JSON.parse(r._value); } catch (e) { continue; }
        if (r.senal === "GD.PHONE1.BAT1.soh_estimate") salud.push([t, v.salud, v.inferior, v.superior]);
        else if (v.para_dia) {
            // Si una noche se decidió dos veces (por ejemplo, tras una respuesta del usuario), vale la última
            const previa = decisiones[v.para_dia];
            if (previa && previa.t > t) continue;
            const q = v.pregunta;
            decisiones[v.para_dia] = {t: t, para_dia: v.para_dia, limite: v.limite, consumo: v.consumo_previsto,
                dudosa: !!v.dudosa, explicacion: v.explicacion || "",
                pregunta: q ? {texto: q.texto, estado: q.estado, respuesta: q.respuesta} : null};
        }
    }
}
const porTiempo = (a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0);
const serieNivel = Object.values(nivel).sort(porTiempo);
return responder({datos: {
    desde: msg.intervalo.desde || primero, hasta: msg.intervalo.hasta,
    nivel: serieNivel, limite: limite.sort(porTiempo), soh: soh.sort(porTiempo), salud: salud.sort(porTiempo),
    decisiones: Object.values(decisiones).sort((a, b) => (a.para_dia < b.para_dia ? -1 : 1)),
}});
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
         "outputs": 3, "timeout": 0, "noerr": 0, "initialize": "", "finalize": "", "libs": [],
         "x": 340, "y": 180, "wires": [["app-ws-out"], ["app-out-bus"], ["app-http-historico"]]},
        {"id": "app-http-historico", "type": "http request", "z": "app-pestana", "name": "Histórico de un intervalo",
         "method": "use", "ret": "txt", "paytoqs": "ignore", "url": "", "tls": "", "persist": False, "proxy": "",
         "insecureHTTPParser": False, "authType": "", "senderr": False, "headers": [], "x": 570, "y": 380,
         "wires": [["app-f-historico"]]},
        {"id": "app-f-historico", "type": "function", "z": "app-pestana", "name": "Histórico para la aplicación",
         "func": HISTORICO, "outputs": 1, "timeout": 0, "noerr": 0, "initialize": "", "finalize": "", "libs": [],
         "x": 800, "y": 380, "wires": [["app-ws-out"]]},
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
