// Aplicación del panel (PAN, DD-13 y DEC-24). Recibe del panel (Node-RED) los mensajes del bus del gemelo por un
// WebSocket y le envía las órdenes del usuario. No se conecta al bus directamente.
// Antes de nada se inicia sesión con un rol (DD-07, DEC-26). El token de la sesión se guarda en la pestaña
// (sessionStorage) para no pedir la contraseña en cada reconexión; al cerrar la pestaña se pierde.

const $ = (id) => document.getElementById(id);
const ZONA = "Europe/Madrid";
const coma = (x, d = 0) => Number(x).toFixed(d).replace(".", ",");
const hora = (ts) => ts ? new Date(ts).toLocaleTimeString("es-ES", {timeZone: ZONA, hour: "2-digit", minute: "2-digit"}) : "—";
const fechaLarga = (s) => new Date(s + "T12:00:00Z").toLocaleDateString("es-ES", {day: "numeric", month: "long", year: "numeric"});
// Día y hora de un aviso, en tiempo simulado
const cuando = (ts) => ts ? new Date(ts).toLocaleString("es-ES", {timeZone: ZONA, day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"}) : "—";
const HORAS_GRAFICA = 48;

const estado = {
  nivel: null, enchufado: null, dormir: null, temperatura: null, soh: null, limite: null,
  salud: null, recomendacion: null, riesgo: null, eventos: [], instante: null, pausa: false,
  historial: [], servicios: {}, registro: [], avisos: [], supervision: [], recursos: null, valores: {}, tasa: 0, flujo: "sin-datos",
};

// --- Escena 3D (se carga aparte para que el panel funcione aunque falle el 3D) -------------------------
let escena = null;
import("./escena.js")
  .then((m) => m.crearEscena($("escena"), {alSeleccionar: mostrarFicha}))
  .then((e) => { escena = e; escena.actualizar(estado); })
  .catch((err) => console.error("No se pudo cargar la escena 3D", err));

// --- Conexión con el panel ---------------------------------------------------------------------------
let ws = null;
function conectar() {
  ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/gemelo`);
  ws.onopen = () => {
    pastilla("p-conexion", true, "Conectado");
    const token = sessionStorage.getItem("token");
    if (token) enviar({tipo: "hola", token});
    else mostrarEntrada("");
  };
  ws.onclose = () => { pastilla("p-conexion", false, "Sin conexión"); setTimeout(conectar, 2000); };
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.tipo === "sesion") {
      sessionStorage.setItem("token", m.token);
      document.body.classList.remove("sin-sesion", "rol-lector", "rol-operador", "rol-administrador");
      document.body.classList.add("rol-" + m.rol);
      $("p-usuario").querySelector("span").textContent = m.usuario;
      $("f-entrada").reset();
      $("entrada-error").textContent = "";
    } else if (m.tipo === "denegado") {
      sessionStorage.removeItem("token");
      mostrarEntrada(m.texto);
    } else if (m.tipo === "foto") {
      estado.historial = m.historial || [];
      estado.registro = m.registro || [];
      estado.avisos = m.avisos || [];
      estado.supervision = m.supervision || [];
      estado.recursos = m.recursos || null;
      for (const [tema, datos] of Object.entries(m.temas || {})) procesar(tema, datos, false);
      pintarTodo();
    } else if (m.tipo === "msg") {
      procesar(m.tema, m.datos, true);
    } else if (m.tipo === "recursos") {
      estado.recursos = m.datos;
      pintarRecursos();
    } else if (m.tipo === "historico") {
      recibirHistorico(m);
    } else if (m.tipo === "nota") {
      $("evento-nota").textContent = m.texto;
    }
  };
}
const enviar = (m) => ws && ws.readyState === 1 && ws.send(JSON.stringify(m));

function mostrarEntrada(texto) {
  document.body.classList.remove("rol-lector", "rol-operador", "rol-administrador");
  document.body.classList.add("sin-sesion");
  $("cajon").classList.remove("abierto");
  $("entrada-error").textContent = texto || "";
}

// ok: true (verde), false (rojo) o null (gris, sin fallo)
function pastilla(id, ok, texto) {
  const p = $(id);
  p.classList.toggle("ok", ok === true);
  p.classList.toggle("mal", ok === false);
  p.querySelector("span").textContent = texto;
}

// --- Mensajes del bus -----------------------------------------------------------------------------------
function procesar(tema, d, enVivo) {
  if (tema === "gemelo/sistema/activo") { estado.estadoActivo = d && d.estado; return; }
  if (tema === "gemelo/sistema/activo/latido") {
    estado.latidoActivo = Date.now();
    estado.instante = d.instante_simulado;
    estado.pausa = !!d.pausa;
    estado.velocidad = d.velocidad;
    pintarReloj();
    return;
  }
  if (tema.startsWith("gemelo/sistema/estado/") || tema.startsWith("gemelo/sistema/latido/")) {
    const [, , tipo, nombre] = tema.split("/");
    const s = estado.servicios[nombre] = estado.servicios[nombre] || {};
    if (tipo === "estado") s.estado = d && d.estado;
    else s.latido = Date.now();
    if (enVivo) pintarServicios();
    return;
  }
  if (tema === "gemelo/sistema/registro") {
    estado.registro.unshift(d);
    estado.registro.length = Math.min(estado.registro.length, 60);
    if (enVivo) pintarRegistro();
    return;
  }
  // Avisos ya repartidos por el servicio de notificaciones (DEC-25): los del operador van a la tarjeta «Avisos»
  // y todos, también los del operador, a la supervisión de la administración.
  if (tema === "gemelo/notificaciones/operador") {
    estado.avisos.unshift(d);
    estado.avisos.length = Math.min(estado.avisos.length, 20);
    if (enVivo) pintarAvisos();
    return;
  }
  if (tema === "gemelo/notificaciones/administrador") {
    estado.supervision.unshift(d);
    estado.supervision.length = Math.min(estado.supervision.length, 40);
    if (enVivo) pintarSupervision();
    return;
  }
  const b = d && d.body;
  if (!d || d.type !== "tag" || !b) return;
  estado.valores[b.t] = b;
  switch (tema) {
    case "gemelo/PHONE1/BAT1/level":
      if (b.v === null) break;
      estado.nivel = b.v;
      estado.instanteNivel = b.ts;
      if (enVivo) {
        // El latido llega cada 10 s reales, que a velocidad alta son horas simuladas: las medidas adelantan el reloj.
        if (!estado.instante || Date.parse(b.ts) > Date.parse(estado.instante)) { estado.instante = b.ts; pintarReloj(); }
        estado.historial.push([b.ts, b.v, estado.enchufado ? 1 : 0, estado.limite]);
        const corte = Date.parse(b.ts) - HORAS_GRAFICA * 3600e3;
        while (estado.historial.length && Date.parse(estado.historial[0][0]) < corte) estado.historial.shift();
      }
      break;
    case "gemelo/PHONE1/status/plugged": estado.enchufado = b.v === null ? null : b.v === 1; break;
    case "gemelo/PHONE1/status/sleep": estado.dormir = b.v === null ? null : b.v === 1; break;
    case "gemelo/PHONE1/BAT1/temperature": estado.temperatura = b.v; break;
    case "gemelo/PHONE1/BAT1/soh": estado.soh = b.v; break;
    case "gemelo/CHARGER1/limit/command/feedback": estado.limite = b.v; break;
    case "gemelo/GD/PHONE1/recommendation": estado.recomendacion = b.v; break;
    case "gemelo/GD/PHONE1/BAT1/soh_estimate": estado.salud = b.v; break;
    case "gemelo/GD/USER1/risk": estado.riesgo = b.v; break;
    case "gemelo/USER1/CAL1/events/tomorrow": estado.eventos = Array.isArray(b.v) ? b.v : []; break;
    default: return;
  }
  if (enVivo) pintarTodo();
}

// --- Estado del flujo de energía --------------------------------------------------------------------
function calcularFlujo() {
  const h = estado.historial;
  estado.tasa = 0;
  if (h.length >= 2) {
    // Pendiente del nivel en la última hora simulada (%/h): positiva si carga y negativa si gasta.
    const fin = h[h.length - 1];
    let ini = h[h.length - 2];
    for (let i = h.length - 2; i >= 0; i--) {
      ini = h[i];
      if (Date.parse(fin[0]) - Date.parse(h[i][0]) >= 3600e3) break;
    }
    const dt = (Date.parse(fin[0]) - Date.parse(ini[0])) / 3600e3;
    if (dt > 0) estado.tasa = (fin[1] - ini[1]) / dt;
  }
  const lim = estado.limite;
  if (estado.nivel === null) estado.flujo = "sin-datos";
  else if (estado.enchufado && estado.tasa > 0.3) estado.flujo = "carga";
  else if (estado.enchufado && estado.dormir && lim !== null && estado.nivel >= lim - 1) estado.flujo = "corte";
  else if (!estado.enchufado && estado.tasa < -0.05) estado.flujo = "gasto";
  else estado.flujo = "reposo";
}

// --- Pintado -------------------------------------------------------------------------------------------
function pintarTodo() {
  calcularFlujo();
  pintarAhora();
  pintarDecision();
  pintarSalud();
  pintarRiesgo();
  pintarEventos();
  pintarAvisos();
  pintarServicios();
  pintarSupervision();
  pintarRecursos();
  pintarRegistro();
  pintarGrafica();
  if (escena) escena.actualizar(estado);
}

function colorNivel(n) {
  return n < 20 ? "var(--rojo)" : n < 40 ? "var(--ambar)" : "var(--cian)";
}

function pintarAhora() {
  const n = estado.nivel;
  $("v-nivel").textContent = n === null ? "—" : Math.round(n);
  const a = $("anillo");
  a.style.strokeDashoffset = 326.7 * (1 - (n || 0) / 100);
  a.style.stroke = colorNivel(n || 0);
  a.style.color = colorNivel(n || 0);
  $("v-temp").textContent = estado.temperatura === null ? "—" : coma(estado.temperatura, 1) + " °C";
  $("v-enchufe").textContent = estado.enchufado === null ? "—" : estado.enchufado ? "Enchufado" : "Desenchufado";
  $("v-dormir").textContent = estado.dormir === null ? "—" : estado.dormir ? "Activado" : "Desactivado";
  $("v-limite").textContent = estado.limite === null ? "—" : estado.limite + " %";
  const t = Math.abs(estado.tasa);
  const textos = {
    "sin-datos": ["Sin datos", ""],
    // El límite del gemelo solo se aplica en la carga nocturna; las cargas de día son de otro cargador.
    carga: estado.dormir ? [`Cargando hasta el ${estado.limite} % · +${coma(t, 0)} %/h`, "carga"]
      : [`Carga de día sin límite · +${coma(t, 0)} %/h`, "carga"],
    corte: [`Carga detenida en el límite del ${estado.limite} %`, "corte"],
    gasto: [`Gastando ${coma(t, 1)} %/h`, "gasto"],
    reposo: ["En reposo", ""],
  };
  const [texto, clase] = textos[estado.flujo];
  $("v-flujo").textContent = texto;
  $("v-flujo").style.color = clase === "gasto" ? "var(--ambar)" : clase === "corte" ? "var(--verde)" : "var(--cian)";
  const chip = $("chip-estado");
  chip.className = "chip-estado " + clase;
  chip.querySelector("span").textContent = texto;
}

function pintarDecision() {
  const v = estado.recomendacion;
  if (!v) return;
  $("d-titulo").textContent = v.tipo === "decision" ? "Decisión de esta noche" : "Previsión para esta noche";
  $("d-limite").textContent = v.limite;
  $("d-dia").textContent = "Para el " + new Date(v.para_dia + "T12:00:00Z").toLocaleDateString("es-ES", {weekday: "long", day: "numeric", month: "long"});
  $("d-corte").textContent = v.hora_corte_estimada ? "Corte hacia las " + hora(v.hora_corte_estimada) : "";
  $("d-consumo").textContent = v.consumo_previsto != null ? `Consumo previsto: ${Math.round(v.consumo_previsto)} %` : "";
  $("d-explicacion").textContent = v.explicacion || "";
  $("d-explicacion").title = "Pulsa para ver la explicación completa";
  const riesgo = 1 / (v.riesgo_dias || 90);
  const filas = Object.keys(v.probabilidades || {}).map(Number).sort((a, b) => a - b).map((L) => {
    const p = v.probabilidades[L];
    const c = v.costes ? v.costes[L] : null;
    // Verde: cumple el riesgo con todo su intervalo; ámbar: solo la estimación; rojo: no lo cumple.
    const color = p.superior <= riesgo ? "var(--verde)" : p.p <= riesgo ? "var(--ambar)" : "var(--rojo)";
    const escala = (x) => Math.min(100, 100 * x / (3 * riesgo));
    return `<div class="limite-fila${L === v.limite ? " aplicado" : ""}" title="Probabilidad de incidente: ${coma(100 * p.p, 2)} % (intervalo ${coma(100 * p.inferior, 2)} – ${coma(100 * p.superior, 2)} %)">
      <b>${L} %</b>
      <div class="limite-barra"><span style="width:${escala(p.p)}%;background:${color}"></span><em style="left:${escala(riesgo)}%"></em></div>
      <span class="limite-coste">${c ? coma(c.euros * 100, 1) + " cts/día" : "—"}</span></div>`;
  });
  $("d-limites").innerHTML = filas.join("");
  const q = v.pregunta;
  const pendiente = q && q.estado === "pendiente";
  $("t-pregunta").classList.toggle("oculto", !pendiente);
  if (pendiente) {
    $("q-texto").textContent = q.texto;
    $("t-pregunta").dataset.id = q.id;
  }
}

function pintarSalud() {
  const v = estado.salud;
  if (!v) {
    if (estado.soh !== null) $("h-salud").textContent = estado.soh;
    return;
  }
  $("h-salud").textContent = coma(v.salud, 1);
  $("h-intervalo").textContent = `Intervalo del 90 %: ${coma(v.inferior, 1)} – ${coma(v.superior, 1)} %`;
  $("h-barra").style.width = Math.max(0, Math.min(100, (v.salud - 80) / 20 * 100)) + "%";
  const f = (l) => l ? fechaLarga(l.fecha) : "calculando…";
  $("h-gemelo").textContent = f(v.llegada_umbral);
  $("h-maximo").textContent = f(v.llegada_umbral_maximo);
  $("h-meses").textContent = v.llegada_umbral && v.llegada_umbral_maximo
    ? "+" + coma((v.llegada_umbral.dias.mediana - v.llegada_umbral_maximo.dias.mediana) / 30.4, 1) + " meses" : "—";
}

function pintarRiesgo() {
  // Sin valor guardado, el servicio de decisión usa el riesgo por defecto, el que indica la recomendación
  const r = estado.riesgo ?? (estado.recomendacion && estado.recomendacion.riesgo_dias) ?? 90;
  for (const b of $("riesgo").querySelectorAll("button")) b.classList.toggle("activo", Number(b.dataset.valor) === r);
}

const ICONOS = {
  carplay: '<path d="M5 16l1.5-5h11l1.5 5M4 16h16v3H4zM7 19v1M17 19v1"/>',
  clase: '<path d="M4 6l8-3 8 3-8 3zM7 8v5c0 1.5 2.5 3 5 3s5-1.5 5-3V8"/>',
  clase_datos: '<path d="M3 9a13 13 0 0 1 18 0M6 12.5a8.5 8.5 0 0 1 12 0M9 16a4 4 0 0 1 6 0M12 19.5h0"/>',
  gimnasio: '<path d="M3 10v4M6 8v8M18 8v8M21 10v4M6 12h12"/>',
  noche_fuera: '<path d="M18 15a7 7 0 0 1-9-9 7 7 0 1 0 9 9z"/>',
  cena: '<path d="M7 3v8M5 3v4a2 2 0 0 0 4 0V3M7 11v10M16 3c-2 2-2 6 0 8v10"/>',
  cine: '<path d="M4 6h16v12H4zM8 6v12M16 6v12M4 10h4M4 14h4M16 10h4M16 14h4"/>',
  social: '<path d="M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3 20c0-3 3-5 6-5s6 2 6 5M16 11a3 3 0 1 0 0-6M18 15c2 .5 3 2.5 3 5"/>',
  salida_corta: '<path d="M13 4a1.5 1.5 0 1 0 0 3M10 21l2-6 3 3v3M8 11l3-3 3 2 3 1M12 15l-1-4"/>',
  dia_fuera: '<path d="M4 8h16v11H4zM9 8V5h6v3"/>',
  casa: '<path d="M4 11l8-7 8 7v9H4z"/>',
};
const icono = (a) => `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${ICONOS[a] || ICONOS.casa}</svg>`;

function pintarEventos() {
  const ev = estado.eventos;
  $("eventos").innerHTML = ev.length ? ev.map((e) =>
    `<li><span class="icono-act">${icono(e.actividad)}</span><div>${e.titulo}<small>${hora(e.inicio)} – ${hora(e.fin)}</small></div></li>`).join("")
    : '<li class="tenue">Sin eventos: el gemelo supone un día en casa</li>';
}

const NIVEL = {informacion: "Información", aviso: "Aviso", alarma: "Alarma"};

function filaAviso(x, conDestino) {
  const rep = x.repeticiones ? ` · repetido ${x.repeticiones} ${x.repeticiones === 1 ? "vez" : "veces"}` : "";
  const dest = conDestino ? ` · para el ${x.destino}` : "";
  return `<li class="${x.nivel || ""}"><small>${NIVEL[x.nivel] || "Aviso"} · ${cuando(x.instante)} · ${x.origen || "gemelo"}${dest}${rep}</small>${x.mensaje}</li>`;
}

function pintarAvisos() {
  // La pregunta del día tiene su propia tarjeta
  const a = estado.avisos.filter((x) => !(x.datos && x.datos.tipo === "pregunta")).slice(0, 6);
  $("avisos").innerHTML = a.length ? a.map((x) => filaAviso(x, false)).join("") : '<li class="tenue">Sin avisos</li>';
}

function pintarSupervision() {
  const a = estado.supervision.slice(0, 40);
  $("supervision").innerHTML = a.length ? a.map((x) => filaAviso(x, true)).join("") : '<li class="tenue">Sin avisos</li>';
}

function pintarServicios() {
  const filas = Object.keys(estado.servicios).sort().map((n) => {
    const s = estado.servicios[n];
    const vivo = s.estado === "activo" && s.latido && Date.now() - s.latido < 30000;
    return `<li class="${vivo ? "ok" : "mal"}"><i></i><div>${n}<small>${vivo ? "activo" : (s.estado || "sin latido")}</small></div></li>`;
  });
  $("servicios").innerHTML = filas.join("") || '<li class="tenue">Sin datos</li>';
  const activo = estado.latidoActivo && Date.now() - estado.latidoActivo < 30000;
  // Al terminar el año, el simulador sigue enviando su latido pero ya no avanza: se indica en gris.
  // Para empezar otro año se borran los volúmenes, y con ellos este estado retenido del bus.
  if (estado.estadoActivo === "finalizado") return pastilla("p-activo", null, "Año simulado terminado");
  // Sin latido del activo, se indica el motivo que publica el conector en gemelo/sistema/activo
  const motivo = {caido: "Activo desconectado"}[estado.estadoActivo] || "Activo sin datos";
  pastilla("p-activo", !!activo, activo ? "Activo conectado" : motivo);
}

// CPU y memoria de cada contenedor, que Node-RED consulta al histórico cada 10 s (DEC-27)
function pintarRecursos() {
  const r = estado.recursos;
  if (!r) return;
  const mb = (b) => b == null ? "—" : coma(b / 1024 ** 2, 0) + " MB";
  // La barra de cada contenedor es relativa al que más memoria usa
  const maximo = Math.max(1, ...Object.values(r.servicios).map((s) => s.memoria || 0));
  const filas = Object.entries(r.servicios).sort((a, b) => (b[1].memoria || 0) - (a[1].memoria || 0)).map(([n, s]) =>
    `<li><div>${n === "nodered" ? "panel (nodered)" : n}</div><span>${s.cpu == null ? "—" : coma(s.cpu, 1) + " %"}</span><span>${mb(s.memoria)}</span>` +
    `<div class="barra-recurso"><i style="width:${(100 * (s.memoria || 0) / maximo).toFixed(1)}%"></i></div></li>`);
  $("recursos").innerHTML = filas.join("") || '<li class="tenue">Sin datos</li>';
  $("r-total").textContent = coma(r.memoria_total / 1024 ** 3, 2) + " GB";
  $("r-barra").style.width = Math.min(100, 100 * r.memoria_total / r.limite).toFixed(1) + "%";
}

function pintarRegistro() {
  $("registro").innerHTML = estado.registro.length ? estado.registro.map((r) =>
    `<li class="${r.gravedad || r.nivel || ""}"><small>${hora(r.instante)} · ${r.servicio || r.origen || ""}</small>${r.mensaje}</li>`).join("")
    : '<li class="tenue">Sin entradas</li>';
}

function pintarReloj() {
  if (!estado.instante) return;
  const d = new Date(estado.instante);
  $("reloj-hora").textContent = d.toLocaleTimeString("es-ES", {timeZone: ZONA, hour: "2-digit", minute: "2-digit"});
  $("reloj-fecha").textContent = d.toLocaleDateString("es-ES", {timeZone: ZONA, weekday: "long", day: "numeric", month: "long"});
  $("b-pausa").classList.toggle("en-pausa", estado.pausa);
  const s = $("s-velocidad");
  if (estado.velocidad && document.activeElement !== s) s.value = String(estado.velocidad);
}

function pintarGrafica() {
  const svg = $("grafica");
  const W = svg.clientWidth || 600, H = svg.clientHeight || 120;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const h = estado.historial;
  if (h.length < 2) { svg.innerHTML = ""; return; }
  const izq = 30, abajo = 16;
  const t1 = Date.parse(h[h.length - 1][0]), t0 = t1 - HORAS_GRAFICA * 3600e3;
  const x = (t) => izq + (W - izq) * (t - t0) / (t1 - t0);
  const arriba = 8;
  const y = (v) => arriba + (H - abajo - arriba) * (1 - v / 100);
  let s = `<defs><linearGradient id="gr" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#38e1ff" stop-opacity="0.35"/><stop offset="1" stop-color="#38e1ff" stop-opacity="0"/></linearGradient></defs>`;
  for (const v of [0, 50, 100]) s += `<line x1="${izq}" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="rgba(148,178,230,0.1)"/><text x="0" y="${y(v) + 4}" fill="#8a97ad" font-size="10">${v}%</text>`;
  // Tramos enchufado
  let inicio = null;
  h.forEach((p, i) => {
    const t = Date.parse(p[0]);
    if (p[2] && inicio === null) inicio = t;
    if ((!p[2] || i === h.length - 1) && inicio !== null) {
      s += `<rect x="${x(inicio)}" y="${arriba}" width="${Math.max(1, x(t) - x(inicio))}" height="${H - abajo - arriba}" fill="rgba(56,225,255,0.08)"/>`;
      inicio = null;
    }
  });
  const pts = h.filter((p) => Date.parse(p[0]) >= t0).map((p) => [x(Date.parse(p[0])), y(p[1])]);
  if (pts.length > 1) {
    const linea = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + "," + p[1].toFixed(1)).join("");
    s += `<path d="${linea}L${pts[pts.length - 1][0]},${H - abajo}L${pts[0][0]},${H - abajo}Z" fill="url(#gr)"/>`;
    s += `<path d="${linea}" fill="none" stroke="#38e1ff" stroke-width="2" style="filter:drop-shadow(0 0 4px #38e1ff)"/>`;
  }
  const lims = h.filter((p) => p[3] != null && Date.parse(p[0]) >= t0);
  if (lims.length > 1) {
    s += `<path d="${lims.map((p, i) => (i ? "L" : "M") + x(Date.parse(p[0])).toFixed(1) + "," + y(p[3]).toFixed(1)).join("")}" fill="none" stroke="#3ddc97" stroke-width="1.5" stroke-dasharray="4 4"/>`;
  }
  for (let k = 0; k <= HORAS_GRAFICA; k += 12) {
    const t = t0 + k * 3600e3;
    s += `<text x="${x(t)}" y="${H - 2}" fill="#8a97ad" font-size="10" text-anchor="${k === 0 ? "start" : k === HORAS_GRAFICA ? "end" : "middle"}">${new Date(t).toLocaleString("es-ES", {timeZone: ZONA, weekday: "short", hour: "2-digit", minute: "2-digit"})}</text>`;
  }
  svg.innerHTML = s;
}

// --- Histórico de cualquier intervalo (REQ-0100, DEC-29) --------------------------------------------------
// Node-RED consulta el histórico y devuelve el nivel mínimo y máximo de cada paso (unos 240 por intervalo), el
// límite aplicado cada noche, la salud y las decisiones. Las fechas son del tiempo simulado, en hora peninsular.
let historico = null;
let peticionHistorico = 0;
const escapar = (t) => String(t).replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const diaMadrid = (t) => new Date(t).toLocaleDateString("sv-SE", {timeZone: ZONA});
// Diferencia de la hora peninsular con UTC en un instante (1 h en invierno y 2 h en verano)
function desfaseMadrid(t) {
  const nombre = new Intl.DateTimeFormat("en-US", {timeZone: ZONA, timeZoneName: "shortOffset"})
    .formatToParts(new Date(t)).find((p) => p.type === "timeZoneName").value;
  const m = /GMT([+-])?(\d+)?(?::(\d+))?/.exec(nombre);
  const minutos = Number(m[2] || 0) * 60 + Number(m[3] || 0);
  return (m[1] === "-" ? -1 : 1) * minutos * 60e3;
}
const inicioDia = (dia) => { const t = Date.parse(dia + "T00:00:00Z"); return t - desfaseMadrid(t); };

function pedirHistorico(desde, hasta) {
  peticionHistorico += 1;
  historico = null;
  $("hi-estado").textContent = "Consultando el histórico…";
  enviar({tipo: "historico", peticion: peticionHistorico, desde: desde, hasta: hasta});
}

function intervaloRapido(dias) {
  for (const b of $("hi-rapidos").children) b.classList.toggle("activo", Number(b.dataset.dias) === dias);
  const fin = estado.instante ? Date.parse(estado.instante) : Date.now();
  pedirHistorico(dias ? new Date(fin - dias * 86400e3).toISOString() : null, new Date(fin).toISOString());
}

function recibirHistorico(m) {
  if (m.peticion !== peticionHistorico) return;  // respuesta de una consulta anterior
  if (m.error) {
    $("hi-estado").textContent = m.error;
    return;
  }
  historico = m.datos;
  if (historico.desde) $("hi-desde").value = diaMadrid(historico.desde);
  $("hi-hasta").value = diaMadrid(historico.hasta);
  pintarHistorico();
}

// Ejes de una gráfica del histórico: devuelve las escalas y el SVG del fondo
function ejesHistorico(svg, t0, t1, ymin, ymax, marcasY, textoY) {
  const W = svg.clientWidth || 800, H = svg.clientHeight || 180;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const izq = 38, abajo = 18, arriba = 8;
  const x = (t) => izq + (W - izq - 6) * (t - t0) / Math.max(1, t1 - t0);
  const y = (v) => arriba + (H - abajo - arriba) * (1 - (v - ymin) / (ymax - ymin));
  let s = "";
  for (const v of marcasY) s += `<line x1="${izq}" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="rgba(148,178,230,0.1)"/><text x="0" y="${y(v) + 4}" fill="#8a97ad" font-size="10">${textoY(v)}</text>`;
  // Seis fechas en el eje horizontal (tres en un móvil), con la hora solo si el intervalo es corto
  const dias = (t1 - t0) / 86400e3;
  const formato = dias <= 3 ? {weekday: "short", hour: "2-digit", minute: "2-digit"} : dias <= 90 ? {day: "numeric", month: "short"} : {month: "short", year: "2-digit"};
  const n = W < 560 ? 2 : 5;
  for (let k = 0; k <= n; k++) {
    const t = t0 + (t1 - t0) * k / n;
    s += `<text x="${x(t)}" y="${H - 3}" fill="#8a97ad" font-size="10" text-anchor="${k === 0 ? "start" : k === n ? "end" : "middle"}">${new Date(t).toLocaleString("es-ES", Object.assign({timeZone: ZONA}, formato))}</text>`;
  }
  return {x, y, s, H, abajo};
}

const ruta = (puntos) => puntos.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + "," + p[1].toFixed(1)).join("");
// Línea escalonada: cada valor se mantiene hasta el siguiente (el límite de una noche, la salud del móvil)
function escalones(puntos, xFin) {
  const r = [];
  puntos.forEach((p, i) => { if (i) r.push([p[0], r[r.length - 1][1]]); r.push(p); });
  if (r.length) r.push([xFin, r[r.length - 1][1]]);
  return r;
}

function pintarHistorico() {
  const h = historico;
  if (!h || !$("d-historico").open) return;
  const t0 = Date.parse(h.desde), t1 = Date.parse(h.hasta);
  const noches = h.decisiones.length;
  $("hi-estado").textContent = h.nivel.length
    ? `Del ${new Date(t0).toLocaleString("es-ES", {timeZone: ZONA, day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit"})} al ${new Date(t1).toLocaleString("es-ES", {timeZone: ZONA, day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit"})} (tiempo simulado).`
    : "No hay datos en ese intervalo.";

  // Nivel: banda entre el mínimo y el máximo de cada paso, y límite aplicado cada noche
  const g = ejesHistorico($("hi-nivel"), t0, t1, 0, 100, [0, 25, 50, 75, 100], (v) => v + "%");
  let s = g.s;
  const max = h.nivel.filter((p) => p[2] !== null).map((p) => [g.x(Date.parse(p[0])), g.y(p[2])]);
  const min = h.nivel.filter((p) => p[1] !== null).map((p) => [g.x(Date.parse(p[0])), g.y(p[1])]);
  if (max.length > 1) {
    s += `<path d="${ruta(max)}${ruta(min.slice().reverse()).replace("M", "L")}Z" fill="rgba(56,225,255,0.22)"/>`;
    s += `<path d="${ruta(max)}" fill="none" stroke="#38e1ff" stroke-width="1.5" style="filter:drop-shadow(0 0 3px #38e1ff)"/>`;
    s += `<path d="${ruta(min)}" fill="none" stroke="#38e1ff" stroke-width="1" stroke-opacity="0.6"/>`;
  }
  const lim = h.limite.map((p) => [g.x(Date.parse(p[0])), g.y(p[1])]);
  if (lim.length) s += `<path d="${ruta(escalones(lim, g.x(t1)))}" fill="none" stroke="#3ddc97" stroke-width="1.5" stroke-dasharray="4 4"/>`;
  $("hi-nivel").innerHTML = s;

  // Salud: la estimada por el gemelo, con su intervalo del 90 %, y la que muestra el móvil (en enteros)
  const valores = h.salud.flatMap((p) => [p[2], p[3]]).concat(h.soh.map((p) => p[1])).filter((v) => v != null);
  const smin = valores.length ? Math.floor(Math.min(...valores) - 0.5) : 80, smax = valores.length ? Math.ceil(Math.max(...valores) + 0.5) : 100;
  const paso = Math.max(1, Math.ceil((smax - smin) / 4));
  const marcas = [];
  for (let v = smin; v <= smax; v += paso) marcas.push(v);
  const gs = ejesHistorico($("hi-salud"), t0, t1, smin, smax, marcas, (v) => v + "%");
  s = gs.s;
  const sup = h.salud.map((p) => [gs.x(Date.parse(p[0])), gs.y(p[3])]);
  const inf = h.salud.map((p) => [gs.x(Date.parse(p[0])), gs.y(p[2])]);
  if (sup.length > 1) s += `<path d="${ruta(sup)}${ruta(inf.slice().reverse()).replace("M", "L")}Z" fill="rgba(56,225,255,0.18)"/>`;
  const movil = h.soh.map((p) => [gs.x(Date.parse(p[0])), gs.y(p[1])]);
  if (movil.length) s += `<path d="${ruta(escalones(movil, gs.x(t1)))}" fill="none" stroke="#8a97ad" stroke-width="1.2" stroke-opacity="0.7"/>`;
  const est = h.salud.map((p) => [gs.x(Date.parse(p[0])), gs.y(p[1])]);
  if (est.length > 1) s += `<path d="${ruta(est)}" fill="none" stroke="#38e1ff" stroke-width="2" style="filter:drop-shadow(0 0 3px #38e1ff)"/>`;
  $("hi-salud").innerHTML = s;

  // Decisiones, de la más reciente a la más antigua, con un resumen de los límites elegidos
  const cuenta = {};
  for (const d of h.decisiones) cuenta[d.limite] = (cuenta[d.limite] || 0) + 1;
  $("hi-resumen").textContent = noches
    ? `${noches} ${noches === 1 ? "noche" : "noches"}: ` + Object.keys(cuenta).map(Number).sort((a, b) => a - b)
      .map((L) => `${cuenta[L]} al ${L} %`).join(" · ") + "."
    : "No hay decisiones en ese intervalo.";
  $("hi-decisiones").innerHTML = h.decisiones.slice().reverse().map((d) => {
    const dia = new Date(d.para_dia + "T12:00:00Z").toLocaleDateString("es-ES", {weekday: "short", day: "numeric", month: "short", year: "numeric"});
    const q = d.pregunta;
    const pregunta = q ? `<br><span class="tenue">Preguntó: «${escapar(q.texto)}» · ${q.estado === "respondida" ? "respuesta: " + (q.respuesta === "si" ? "sí" : "no") : q.estado}</span>` : "";
    // Probabilidad de quedarse sin batería fuera de casa con cada límite, como en la tarjeta de la decisión (REQ-0400,
    // DEC-34)
    const pr = d.probabilidades || {};
    const riesgos = Object.keys(pr).map(Number).sort((a, b) => a - b)
      .map((L) => L === d.limite ? `<b>${L} %: ${coma(100 * pr[L].p, 2)} %</b>` : `${L} %: ${coma(100 * pr[L].p, 2)} %`);
    const lineaRiesgo = riesgos.length ? `<br><span class="tenue">Probabilidad de quedarse sin batería con cada límite: ${riesgos.join(" · ")}${d.riesgo_dias ? ` (máximo aceptado: ${coma(100 / d.riesgo_dias, 2)} %)` : ""}</span>` : "";
    return `<li class="${d.dudosa ? "dudosa" : ""}"><span>Para el ${dia}</span><b class="hi-limite">${d.limite} %</b>
      <span class="hi-exp">${escapar(d.explicacion)}${lineaRiesgo}${pregunta}</span></li>`;
  }).join("");
}

$("b-historico").addEventListener("click", () => {
  $("d-historico").showModal();
  if (estado.instante) $("hi-hasta").max = $("hi-desde").max = diaMadrid(estado.instante);
  intervaloRapido(7);
});
$("hi-cerrar").addEventListener("click", () => $("d-historico").close());
$("hi-rapidos").addEventListener("click", (e) => {
  const dias = e.target.dataset.dias;
  if (dias !== undefined) intervaloRapido(Number(dias));
});
$("f-historico").addEventListener("submit", (e) => {
  e.preventDefault();
  for (const b of $("hi-rapidos").children) b.classList.remove("activo");
  const desde = $("hi-desde").value, hasta = $("hi-hasta").value;
  if (hasta < desde) { $("hi-estado").textContent = "La fecha final es anterior a la inicial."; return; }
  const dia = (d) => new Date(Date.parse(d + "T00:00:00Z") + 86400e3).toISOString().slice(0, 10);
  pedirHistorico(new Date(inicioDia(desde)).toISOString(), new Date(inicioDia(dia(hasta))).toISOString());
});
window.addEventListener("resize", pintarHistorico);

// --- Ficha de un elemento de la maqueta -----------------------------------------------------------
let maqueta = null;
// La dirección se calcula sin las credenciales que pueda llevar la de la página
fetch(new URL("maqueta/maqueta.json", location.origin + location.pathname)).then((r) => r.json()).then((m) => { maqueta = m; }).catch(() => {});

function valorSenal(t) {
  const b = estado.valores[t];
  if (!b || b.v === null || b.v === undefined) return "—";
  if (typeof b.v === "number") return coma(b.v, Number.isInteger(b.v) ? 0 : 1) + (b.q === 1 ? " (sin com.)" : "");
  return "dato";
}

function mostrarFicha(id) {
  const f = $("ficha-elemento");
  const e = maqueta && maqueta.elementos.find((x) => x.id === id);
  if (!id || !e) { f.classList.add("oculto"); return; }
  const modelos = (e.modelos || []).map((m) => {
    const mod = maqueta.modelos.find((x) => x.id === m);
    return mod ? `${mod.nombre} (${mod.version})` : m;
  });
  f.innerHTML = `<h3>${e.nombre}</h3><div class="id">${e.id} · ${e.tipo.replace(/_/g, " ")}</div>
    <ul>${(e.senales || []).map((s) => `<li><span>${s}</span><b>${valorSenal(s)}</b></li>`).join("")}</ul>
    ${modelos.length ? `<p class="tenue pequeno">Modelos: ${modelos.join(" · ")}</p>` : ""}`;
  f.classList.remove("oculto");
}

// --- Órdenes del usuario ----------------------------------------------------------------------------
$("riesgo").addEventListener("click", (e) => {
  const v = Number(e.target.dataset.valor);
  if (v) { enviar({tipo: "riesgo", valor: v}); estado.riesgo = v; pintarRiesgo(); }
});
$("t-pregunta").addEventListener("click", (e) => {
  const r = e.target.dataset.respuesta;
  if (r) { enviar({tipo: "respuesta", id: $("t-pregunta").dataset.id, valor: r}); $("t-pregunta").classList.add("oculto"); }
});
$("b-pausa").addEventListener("click", () => enviar({tipo: "simulacion", campo: "pausa", valor: !estado.pausa}));
$("s-velocidad").addEventListener("change", (e) => enviar({tipo: "simulacion", campo: "velocidad", valor: Number(e.target.value)}));
$("d-explicacion").addEventListener("click", (e) => e.currentTarget.classList.toggle("abierta"));
$("b-admin").addEventListener("click", () => $("cajon").classList.add("abierto"));
$("b-cerrar").addEventListener("click", () => $("cajon").classList.remove("abierto"));
$("b-evento").addEventListener("click", () => { $("evento-nota").textContent = ""; $("d-evento").showModal(); });
$("f-evento").addEventListener("submit", (e) => {
  if (e.submitter && e.submitter.value !== "enviar") return;
  const datos = Object.fromEntries(new FormData(e.target));
  enviar({tipo: "evento", titulo: datos.titulo, actividad: datos.actividad, inicio: datos.inicio, duracion: Number(datos.duracion)});
});

$("b-parada").addEventListener("click", () => $("d-parada").showModal());
$("d-parada").addEventListener("close", () => {
  if ($("d-parada").returnValue === "detener") enviar({tipo: "parada"});
});
$("f-entrada").addEventListener("submit", (e) => {
  e.preventDefault();
  const datos = Object.fromEntries(new FormData(e.target));
  $("entrada-error").textContent = "";
  enviar({tipo: "entrar", usuario: datos.usuario, clave: datos.clave});
});
$("b-salir").addEventListener("click", () => {
  enviar({tipo: "salir"});
  sessionStorage.removeItem("token");
  // Se recarga la página para no dejar a la vista datos de la sesión anterior, después de dar tiempo a que salga
  // la orden de cierre
  setTimeout(() => location.reload(), 200);
});

window.addEventListener("resize", pintarGrafica);
setInterval(pintarServicios, 5000);
conectar();
