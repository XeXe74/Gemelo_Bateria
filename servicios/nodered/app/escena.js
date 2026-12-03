// Escena 3D del panel (DEC-24). La estructura sale de la maqueta digital (maqueta/modelo_3d.glb): cada pieza visual
// cuelga del nodo glTF con el identificador de su elemento (PHONE1, BAT1, CHARGER1), de forma que la
// geometría sigue a la estructura y no al revés (GDB-MAQ, apartado 5).
import * as THREE from "three";
import {OrbitControls} from "three/addons/controls/OrbitControls.js";
import {GLTFLoader} from "three/addons/loaders/GLTFLoader.js";
import {RoundedBoxGeometry} from "three/addons/geometries/RoundedBoxGeometry.js";
import {RoomEnvironment} from "three/addons/environments/RoomEnvironment.js";
import {EffectComposer} from "three/addons/postprocessing/EffectComposer.js";
import {RenderPass} from "three/addons/postprocessing/RenderPass.js";
import {UnrealBloomPass} from "three/addons/postprocessing/UnrealBloomPass.js";
import {OutputPass} from "three/addons/postprocessing/OutputPass.js";
import {CSS2DRenderer, CSS2DObject} from "three/addons/renderers/CSS2DRenderer.js";

const CIAN = new THREE.Color(0x38e1ff);
const VERDE = new THREE.Color(0x3ddc97);
const AMBAR = new THREE.Color(0xffb547);
const ROJO = new THREE.Color(0xff5c7a);
const FONDO = 0x070c18;

// Medidas en metros, como el glTF de la maqueta
const MOVIL = {ancho: 0.0716, alto: 0.1476, grueso: 0.0078};
const BATERIA = {ancho: 0.050, alto: 0.080, grueso: 0.0042};
const BASE_Y = -0.196;

function texturaSuave() {
  // Brillo muy difuminado, sin núcleo, para el halo de temperatura
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d");
  const r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  r.addColorStop(0, "rgba(255,255,255,0.35)");
  r.addColorStop(0.6, "rgba(255,255,255,0.15)");
  r.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = r;
  g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

function texturaBrillo() {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d");
  const r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  r.addColorStop(0, "rgba(255,255,255,1)");
  r.addColorStop(0.25, "rgba(255,255,255,0.6)");
  r.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = r;
  g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

function colorNivel(n) {
  return n < 20 ? ROJO : n < 40 ? AMBAR : CIAN;
}

function colorTemperatura(t) {
  // 20 °C azul, 32 °C ámbar, 40 °C o más rojo
  const a = new THREE.Color(0x3a7bff);
  if (t <= 20) return a;
  if (t <= 32) return a.lerp(AMBAR, (t - 20) / 12);
  return AMBAR.clone().lerp(ROJO, Math.min(1, (t - 32) / 8));
}

function etiqueta(html) {
  const d = document.createElement("div");
  d.className = "etiqueta-3d";
  d.innerHTML = html;
  return new CSS2DObject(d);
}

function bordes(geometria, opacidad = 0.4) {
  return new THREE.LineSegments(new THREE.EdgesGeometry(geometria, 25),
    new THREE.LineBasicMaterial({color: CIAN, transparent: true, opacity: opacidad}));
}

export async function crearEscena(contenedor, {alSeleccionar}) {
  const renderer = new THREE.WebGLRenderer({antialias: true});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(FONDO, 1);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  contenedor.appendChild(renderer.domElement);
  const etiquetas = new CSS2DRenderer();
  etiquetas.domElement.style.cssText = "position:absolute;inset:0;pointer-events:none";
  contenedor.appendChild(etiquetas.domElement);

  const escena = new THREE.Scene();
  escena.fog = new THREE.Fog(FONDO, 0.6, 1.4);
  const pmrem = new THREE.PMREMGenerator(renderer);
  escena.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

  const camara = new THREE.PerspectiveCamera(30, 1, 0.005, 5);
  camara.position.set(0.3, 0.04, -0.56);
  const controles = new OrbitControls(camara, renderer.domElement);
  controles.target.set(0, -0.072, 0);
  controles.enableDamping = true;
  controles.minDistance = 0.2;
  controles.maxDistance = 0.9;
  controles.maxPolarAngle = Math.PI * 0.62;
  controles.enablePan = false;
  // Balanceo suave alrededor de la vista trasera, para que la batería se vea siempre. Se detiene al tocar la escena.
  const azimut0 = new THREE.Spherical().setFromVector3(camara.position.clone().sub(controles.target)).theta;
  let balanceo = true;
  controles.addEventListener("start", () => { balanceo = false; });

  escena.add(new THREE.AmbientLight(0x6d8bbf, 0.35));
  const luz = new THREE.DirectionalLight(0xffffff, 1.4);
  luz.position.set(0.3, 0.5, -0.4);
  escena.add(luz);
  const contraluz = new THREE.PointLight(0x38e1ff, 0.6, 1);
  contraluz.position.set(-0.2, 0.1, 0.25);
  escena.add(contraluz);

  const brillo = texturaBrillo();

  // --- Suelo: rejilla polar y anillo que se expande ---------------------------------------------
  const suelo = new THREE.Group();
  suelo.position.y = BASE_Y;
  const rejilla = new THREE.PolarGridHelper(0.3, 16, 6, 96, 0x1c3a55, 0x1c3a55);
  rejilla.material.transparent = true;
  rejilla.material.opacity = 0.5;
  suelo.add(rejilla);
  const halo = new THREE.Mesh(new THREE.CircleGeometry(0.22, 64),
    new THREE.MeshBasicMaterial({map: brillo, color: 0x0f3f55, transparent: true, opacity: 0.18, depthWrite: false}));
  halo.rotation.x = -Math.PI / 2;
  suelo.add(halo);
  const pulso = new THREE.Mesh(new THREE.RingGeometry(0.98, 1, 96),
    new THREE.MeshBasicMaterial({color: CIAN, transparent: true, opacity: 0, depthWrite: false, side: THREE.DoubleSide}));
  pulso.rotation.x = -Math.PI / 2;
  suelo.add(pulso);
  escena.add(suelo);

  // --- Estructura de la maqueta ------------------------------------------------------------------
  let nodos = {};
  try {
    const gltf = await new GLTFLoader().loadAsync(new URL("maqueta/modelo_3d.glb", location.origin + location.pathname).href);
    escena.add(gltf.scene);
    for (const id of ["ACT1", "PHONE1", "BAT1", "CHARGER1"]) nodos[id] = gltf.scene.getObjectByName(id);
    // Las piezas sencillas de la maqueta se sustituyen por las del panel. Solo se oculta su material, ya que
    // un nodo con una sola pieza es él mismo la malla y ocultarlo ocultaría también lo que cuelga de él.
    gltf.scene.traverse((o) => {
      if (o.isMesh) for (const m of [].concat(o.material)) m.visible = false;
    });
  } catch (e) {
    console.warn("Sin modelo de la maqueta: se usan sus traslaciones por defecto", e);
    const act = new THREE.Group();
    const phone = new THREE.Group();
    const bat = new THREE.Group();
    const charger = new THREE.Group();
    bat.position.set(0, -0.012, 0);
    charger.position.set(0, -0.15, 0);
    phone.add(bat);
    act.add(phone, charger);
    escena.add(act);
    nodos = {ACT1: act, PHONE1: phone, BAT1: bat, CHARGER1: charger};
  }
  const seleccionables = [];

  // --- PHONE1: carcasa de cristal translúcida ------------------------------------------------------
  const movil = new THREE.Group();
  const gCarcasa = new RoundedBoxGeometry(MOVIL.ancho, MOVIL.alto, MOVIL.grueso, 5, 0.0095);
  const carcasa = new THREE.Mesh(gCarcasa, new THREE.MeshPhysicalMaterial({
    color: 0x22314f, metalness: 0.2, roughness: 0.35, transparent: true, opacity: 0.2, depthWrite: false,
    clearcoat: 0.3, clearcoatRoughness: 0.5, envMapIntensity: 0.35, side: THREE.DoubleSide,
  }));
  carcasa.userData.id = "PHONE1";
  movil.add(carcasa, bordes(gCarcasa, 0.28));
  seleccionables.push(carcasa);
  // Pantalla (cara +z) con el nivel de carga
  const lienzo = document.createElement("canvas");
  lienzo.width = 256; lienzo.height = 540;
  const texPantalla = new THREE.CanvasTexture(lienzo);
  texPantalla.colorSpace = THREE.SRGBColorSpace;
  // Plano que solo se ve por delante, para que por detrás no tape la batería
  const pantalla = new THREE.Mesh(new THREE.PlaneGeometry(0.0675, 0.1435),
    new THREE.MeshBasicMaterial({map: texPantalla, transparent: true, opacity: 0.9, side: THREE.FrontSide}));
  pantalla.position.z = MOVIL.grueso / 2 + 0.0001;
  movil.add(pantalla);
  // Módulo de cámaras (cara -z)
  const modulo = new THREE.Mesh(new RoundedBoxGeometry(0.023, 0.023, 0.0016, 3, 0.005),
    new THREE.MeshPhysicalMaterial({color: 0x1a2438, metalness: 0.6, roughness: 0.2, transparent: true, opacity: 0.85}));
  modulo.position.set(-0.019, 0.057, -MOVIL.grueso / 2 - 0.0007);
  movil.add(modulo);
  for (const [dx, dy] of [[-0.0055, 0.0055], [0.0055, -0.0055]]) {
    const lente = new THREE.Mesh(new THREE.CylinderGeometry(0.0042, 0.0042, 0.0022, 32),
      new THREE.MeshPhysicalMaterial({color: 0x05070c, metalness: 0.9, roughness: 0.2, clearcoat: 1, clearcoatRoughness: 0.3,
        envMapIntensity: 0.3}));
    lente.rotation.x = Math.PI / 2;
    lente.position.set(-0.019 + dx, 0.057 + dy, -MOVIL.grueso / 2 - 0.0012);
    const aro = new THREE.Mesh(new THREE.TorusGeometry(0.0045, 0.0004, 8, 32),
      new THREE.MeshBasicMaterial({color: CIAN, transparent: true, opacity: 0.6}));
    aro.position.copy(lente.position).add(new THREE.Vector3(0, 0, -0.0011));
    movil.add(lente, aro);
  }
  nodos.PHONE1.add(movil);
  const etiMovil = etiqueta("<b>PHONE1</b> · iPhone 15");
  etiMovil.position.set(0, MOVIL.alto / 2 + 0.012, 0);
  nodos.PHONE1.add(etiMovil);

  // --- BAT1: celda con el nivel, la capacidad perdida y el límite ---------------------------------
  const bateria = new THREE.Group();
  const gCelda = new RoundedBoxGeometry(BATERIA.ancho + 0.003, BATERIA.alto + 0.003, BATERIA.grueso + 0.0016, 3, 0.002);
  const celda = new THREE.Mesh(gCelda, new THREE.MeshPhysicalMaterial({
    color: 0x0e1a2c, transparent: true, opacity: 0.35, roughness: 0.9, specularIntensity: 0.1, depthWrite: false,
  }));
  celda.userData.id = "BAT1";
  const bordesCelda = bordes(gCelda, 0.7);
  bateria.add(celda, bordesCelda);
  seleccionables.push(celda);
  const base = -BATERIA.alto / 2;
  const gRelleno = new THREE.BoxGeometry(BATERIA.ancho, 1, BATERIA.grueso);
  gRelleno.translate(0, 0.5, 0);
  const degradado = document.createElement("canvas");
  degradado.width = 4; degradado.height = 128;
  const gd = degradado.getContext("2d");
  const lg = gd.createLinearGradient(0, 0, 0, 128);
  lg.addColorStop(0, "#ffffff");
  lg.addColorStop(1, "#2a3f55");
  gd.fillStyle = lg;
  gd.fillRect(0, 0, 4, 128);
  const matRelleno = new THREE.MeshStandardMaterial({color: 0x06222c, emissive: CIAN, emissiveIntensity: 0.6, transparent: true,
    opacity: 0.85, roughness: 0.4, emissiveMap: new THREE.CanvasTexture(degradado)});
  const relleno = new THREE.Mesh(gRelleno, matRelleno);
  relleno.position.y = base;
  bateria.add(relleno);
  const superficie = new THREE.Mesh(new THREE.BoxGeometry(BATERIA.ancho, 0.0007, BATERIA.grueso + 0.0002),
    new THREE.MeshBasicMaterial({color: 0xffffff}));
  bateria.add(superficie);
  const gPerdida = new THREE.BoxGeometry(BATERIA.ancho, 1, BATERIA.grueso);
  gPerdida.translate(0, -0.5, 0);
  const perdida = new THREE.Mesh(gPerdida, new THREE.MeshStandardMaterial({color: 0x56607a, transparent: true, opacity: 0.7, roughness: 0.9}));
  perdida.position.y = -base;
  bateria.add(perdida);
  const lineaLimite = new THREE.Mesh(new THREE.BoxGeometry(BATERIA.ancho + 0.008, 0.0009, BATERIA.grueso + 0.004),
    new THREE.MeshBasicMaterial({color: VERDE}));
  bateria.add(lineaLimite);
  const etiLimite = etiqueta("Límite");
  bateria.add(etiLimite);
  const calor = new THREE.Sprite(new THREE.SpriteMaterial({map: texturaSuave(), color: 0x3a7bff, transparent: true, opacity: 0.25,
    depthWrite: false, depthTest: false}));
  calor.scale.set(0.15, 0.19, 1);
  calor.renderOrder = -1;
  bateria.add(calor);
  // Burbujas que suben dentro de la celda mientras carga
  const NB = 70;
  const pBurbujas = new Float32Array(NB * 3);
  const vBurbujas = new Float32Array(NB);
  for (let i = 0; i < NB; i++) {
    pBurbujas[3 * i] = (Math.random() - 0.5) * BATERIA.ancho * 0.9;
    pBurbujas[3 * i + 1] = base + Math.random() * 0.02;
    pBurbujas[3 * i + 2] = (Math.random() - 0.5) * BATERIA.grueso * 0.6;
    vBurbujas[i] = 0.5 + Math.random();
  }
  const gB = new THREE.BufferGeometry();
  gB.setAttribute("position", new THREE.BufferAttribute(pBurbujas, 3));
  const burbujas = new THREE.Points(gB, new THREE.PointsMaterial({map: brillo, color: 0xbff6ff, size: 0.0028, transparent: true,
    opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false}));
  burbujas.renderOrder = 10;
  bateria.add(burbujas);
  nodos.BAT1.add(bateria);
  const etiBateria = etiqueta("<b>BAT1</b> · —");
  etiBateria.position.set(BATERIA.ancho / 2 + 0.03, 0.02, 0);
  nodos.BAT1.add(etiBateria);

  // --- CHARGER1: cargador, cable y flujo de energía ------------------------------------------------
  const cargador = new THREE.Group();
  const gBloque = new RoundedBoxGeometry(0.035, 0.028, 0.035, 4, 0.0055);
  // Acabado mate: con barniz, la cara superior reflejaba la luz del entorno y en la GPU se veía como un foco blanco
  const bloque = new THREE.Mesh(gBloque, new THREE.MeshStandardMaterial({color: 0x1c2638, metalness: 0.3, roughness: 0.6,
    envMapIntensity: 0.3, transparent: true, opacity: 0.9}));
  bloque.position.y = -0.03;
  bloque.userData.id = "CHARGER1";
  seleccionables.push(bloque);
  const led = new THREE.Mesh(new THREE.SphereGeometry(0.0018, 16, 16), new THREE.MeshBasicMaterial({color: 0x334155}));
  led.position.set(0, -0.03, -0.0177);
  const bordesBloque = bordes(gBloque, 0.45);
  bordesBloque.position.copy(bloque.position);
  cargador.add(bloque, bordesBloque, led);
  nodos.CHARGER1.add(cargador);
  const etiCargador = etiqueta("<b>CHARGER1</b> · —");
  etiCargador.position.set(0.05, -0.03, 0);
  nodos.CHARGER1.add(etiCargador);

  // El cable va del cargador al conector del móvil, en coordenadas de la escena.
  escena.updateMatrixWorld(true);
  const enEscena = (nodo, x, y, z) => nodo.localToWorld(new THREE.Vector3(x, y, z));
  const desde = enEscena(nodos.CHARGER1, 0, -0.016, 0);
  const puerto = enEscena(nodos.PHONE1, 0, -MOVIL.alto / 2 - 0.006, 0);
  const suelto = desde.clone().add(new THREE.Vector3(0.055, -0.026, -0.03));
  const puntosCable = (fin) => [
    desde.clone(),
    desde.clone().add(new THREE.Vector3(0.022, 0.03, -0.025)),
    desde.clone().lerp(fin, 0.6).add(new THREE.Vector3(-0.02, 0, 0.012)),
    fin.clone().add(new THREE.Vector3(0, -0.012, 0)),
    fin.clone(),
  ];
  let curva = new THREE.CatmullRomCurve3(puntosCable(puerto));
  const matCable = new THREE.MeshStandardMaterial({color: 0x2b3648, roughness: 0.5, emissive: CIAN, emissiveIntensity: 0.08});
  const cable = new THREE.Mesh(new THREE.TubeGeometry(curva, 80, 0.0013, 10), matCable);
  escena.add(cable);
  const conector = new THREE.Mesh(new RoundedBoxGeometry(0.0085, 0.011, 0.0042, 2, 0.0015),
    new THREE.MeshStandardMaterial({color: 0x3a465a, roughness: 0.45, metalness: 0.6, envMapIntensity: 0.4}));
  escena.add(conector);
  let union = 1; // 1 = enchufado, 0 = suelto

  // Cargas de día: el móvil se enchufa a otro cargador (coche, clase o una carga de emergencia), en el que el
  // gemelo no fija el límite. Se dibuja un cable que llega desde fuera de la escena.
  const curvaOtro = new THREE.CatmullRomCurve3([
    enEscena(nodos.PHONE1, -0.2, -0.13, 0.03), enEscena(nodos.PHONE1, -0.11, -0.12, 0.01),
    enEscena(nodos.PHONE1, -0.03, -0.1, 0), puerto.clone().add(new THREE.Vector3(0, -0.012, 0)), puerto.clone(),
  ]);
  const matOtro = new THREE.MeshStandardMaterial({color: 0x5b6478, roughness: 0.6, transparent: true, opacity: 0});
  const cableOtro = new THREE.Mesh(new THREE.TubeGeometry(curvaOtro, 80, 0.0012, 10), matOtro);
  escena.add(cableOtro);
  const etiOtro = etiqueta("Otro cargador · <b>sin límite</b>");
  etiOtro.position.copy(curvaOtro.getPointAt(0.25)).add(new THREE.Vector3(0, 0.012, 0));
  escena.add(etiOtro);

  const NE = 46;
  const pEnergia = new Float32Array(NE * 3);
  const gE = new THREE.BufferGeometry();
  gE.setAttribute("position", new THREE.BufferAttribute(pEnergia, 3));
  // Las partículas van por el eje del cable: se dibujan encima para que el tubo no las tape
  const energia = new THREE.Points(gE, new THREE.PointsMaterial({map: brillo, color: 0xb8f6ff, size: 0.01, transparent: true,
    opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false}));
  energia.renderOrder = 10;
  escena.add(energia);
  let fase = 0;

  // Gasto: chispas que salen del móvil hacia arriba, más rápidas cuanto más consume
  const NG = 90;
  const pGasto = new Float32Array(NG * 3);
  const vida = new Float32Array(NG).fill(-1);
  // Las chispas sin estrenar se guardan fuera de la vista
  for (let i = 0; i < NG; i++) pGasto[3 * i + 1] = -10;
  const velGasto = new Float32Array(NG * 3);
  const gG = new THREE.BufferGeometry();
  gG.setAttribute("position", new THREE.BufferAttribute(pGasto, 3));
  const gasto = new THREE.Points(gG, new THREE.PointsMaterial({map: brillo, color: AMBAR, size: 0.0055, transparent: true,
    opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false}));
  escena.add(gasto);
  let acumulado = 0;

  // --- Postproceso: brillo de las piezas emisivas --------------------------------------------------
  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(escena, camara));
  const bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), 0.7, 0.4, 0.82);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());

  function ajustar() {
    const w = contenedor.clientWidth, h = contenedor.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h);
    composer.setSize(w, h);
    etiquetas.setSize(w, h);
    camara.aspect = w / h;
    camara.updateProjectionMatrix();
  }
  new ResizeObserver(ajustar).observe(contenedor);
  ajustar();

  // --- Selección de piezas -------------------------------------------------------------------------
  const rayo = new THREE.Raycaster();
  let pulsado = null;
  renderer.domElement.addEventListener("pointerdown", (e) => { pulsado = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener("pointerup", (e) => {
    if (!pulsado || Math.hypot(e.clientX - pulsado[0], e.clientY - pulsado[1]) > 5) return;
    const r = renderer.domElement.getBoundingClientRect();
    rayo.setFromCamera(new THREE.Vector2((e.clientX - r.left) / r.width * 2 - 1, -(e.clientY - r.top) / r.height * 2 + 1), camara);
    const hit = rayo.intersectObjects(seleccionables, false)[0];
    // Se prioriza la batería, que está dentro de la carcasa
    const bat = rayo.intersectObject(celda, false)[0];
    alSeleccionar(bat ? "BAT1" : hit ? hit.object.userData.id : null);
  });

  // --- Estado del gemelo ---------------------------------------------------------------------------
  const objetivo = {nivel: 50, salud: 86, limite: 100, temperatura: 25, flujo: "reposo", tasa: 0, enchufado: true, dormir: true};
  const actual = {nivel: 50, salud: 86, limite: 100, temperatura: 25};
  let pantallaClave = "";
  let primera = true;

  function dibujarPantalla(nivel, flujo, limite) {
    const clave = `${Math.round(nivel)}|${flujo}|${limite}`;
    if (clave === pantallaClave) return;
    pantallaClave = clave;
    const g = lienzo.getContext("2d");
    const grad = g.createLinearGradient(0, 0, 0, 540);
    grad.addColorStop(0, "#0b1630");
    grad.addColorStop(1, "#050912");
    g.fillStyle = grad;
    g.fillRect(0, 0, 256, 540);
    const color = flujo === "gasto" ? "#ffb547" : flujo === "corte" ? "#3ddc97" : "#38e1ff";
    g.strokeStyle = "rgba(148,178,230,0.18)";
    g.lineWidth = 14;
    g.beginPath(); g.arc(128, 220, 80, 0, Math.PI * 2); g.stroke();
    g.strokeStyle = color;
    g.lineCap = "round";
    g.beginPath(); g.arc(128, 220, 80, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * nivel / 100); g.stroke();
    g.fillStyle = "#e6edf7";
    g.font = "700 58px Segoe UI, sans-serif";
    g.textAlign = "center";
    g.fillText(Math.round(nivel) + "%", 128, 240);
    g.font = "500 22px Segoe UI, sans-serif";
    g.fillStyle = color;
    const texto = {carga: "Cargando", corte: "Límite alcanzado", gasto: "En uso", reposo: "En reposo"}[flujo] || "";
    g.fillText(texto, 128, 350);
    g.fillStyle = "#8a97ad";
    g.font = "400 18px Segoe UI, sans-serif";
    g.fillText("Límite " + limite + " %", 128, 385);
    texPantalla.needsUpdate = true;
  }

  function actualizar(e) {
    if (e.nivel !== null) objetivo.nivel = e.nivel;
    const s = e.salud ? e.salud.salud : e.soh;
    if (s !== null && s !== undefined) objetivo.salud = s;
    if (e.limite !== null) objetivo.limite = e.limite;
    if (e.temperatura !== null) objetivo.temperatura = e.temperatura;
    objetivo.flujo = e.flujo;
    objetivo.tasa = e.tasa;
    if (e.enchufado !== null) objetivo.enchufado = e.enchufado;
    if (e.dormir !== null && e.dormir !== undefined) objetivo.dormir = e.dormir;
    // Con el primer dato la escena se coloca directamente, sin transición
    if (primera && e.nivel !== null) {
      primera = false;
      Object.assign(actual, {nivel: objetivo.nivel, salud: objetivo.salud, limite: objetivo.limite, temperatura: objetivo.temperatura});
    }
    etiBateria.element.innerHTML = `<b>BAT1</b> · ${e.nivel === null ? "—" : Math.round(e.nivel) + " %"} · salud ${Math.round(objetivo.salud)} %`;
    etiCargador.element.innerHTML = `<b>CHARGER1</b> · límite ${e.limite === null ? "—" : e.limite + " %"}`;
    etiLimite.element.innerHTML = `Límite <b>${objetivo.limite} %</b>`;
  }

  // --- Bucle de animación --------------------------------------------------------------------------
  const reloj = new THREE.Clock();
  const tmp = new THREE.Vector3();
  function animar() {
    const dt = Math.min(reloj.getDelta(), 0.1);
    const t = reloj.elapsedTime;
    const k = 1 - Math.exp(-dt * 3);
    const kr = 1 - Math.exp(-dt * 8);
    for (const c of ["nivel", "salud", "limite", "temperatura"]) actual[c] += (objetivo[c] - actual[c]) * k;

    // Batería: la altura útil es la salud; el nivel y el límite son porcentajes de esa capacidad.
    const util = BATERIA.alto * actual.salud / 100;
    const alto = Math.max(0.0005, util * actual.nivel / 100);
    relleno.scale.y = alto;
    superficie.position.y = base + alto + Math.sin(t * 3) * 0.0002;
    perdida.scale.y = Math.max(0.0001, BATERIA.alto - util);
    const yLim = base + util * actual.limite / 100;
    lineaLimite.position.y = yLim;
    etiLimite.position.set(-BATERIA.ancho / 2 - 0.022, yLim, 0);
    const col = colorNivel(actual.nivel);
    matRelleno.emissive.lerp(col, k);
    matRelleno.emissiveIntensity = 0.5 + 0.12 * Math.sin(t * 2.2);
    superficie.material.color.copy(col).lerp(new THREE.Color(0xffffff), 0.5);
    lineaLimite.material.color.copy(objetivo.flujo === "corte" ? VERDE : VERDE.clone().multiplyScalar(0.7 + 0.3 * Math.sin(t * 4)));
    const ct = colorTemperatura(actual.temperatura);
    calor.material.color.copy(ct);
    calor.material.opacity = 0.15 + Math.max(0, Math.min(0.35, (actual.temperatura - 22) / 30));
    bordesCelda.material.color.copy(CIAN).lerp(ct, Math.max(0, Math.min(1, (actual.temperatura - 24) / 12)));

    // Cable: se suelta o se conecta con una transición suave
    // El cable del cargador inteligente solo se conecta en la carga nocturna (modo Dormir activado)
    const nocturna = objetivo.enchufado && objetivo.dormir;
    const deDia = objetivo.enchufado && !objetivo.dormir;
    const meta = nocturna ? 1 : 0;
    if (Math.abs(union - meta) > 0.001) {
      union += (meta - union) * Math.min(1, dt * 4);
      const fin = suelto.clone().lerp(puerto, union);
      curva = new THREE.CatmullRomCurve3(puntosCable(fin));
      cable.geometry.dispose();
      cable.geometry = new THREE.TubeGeometry(curva, 80, 0.0013, 10);
    }
    conector.position.copy(curva.getPointAt(0.985));
    conector.lookAt(curva.getPointAt(1).add(curva.getTangentAt(1)));
    conector.rotateX(Math.PI / 2);

    // Energía por el cable mientras carga
    const carga = objetivo.flujo === "carga";
    matOtro.opacity += ((deDia ? 0.9 : 0) - matOtro.opacity) * kr;
    cableOtro.visible = matOtro.opacity > 0.01;
    etiOtro.visible = deDia;
    const curvaEnergia = deDia ? curvaOtro : curva;
    energia.material.opacity += ((carga ? 1 : 0) - energia.material.opacity) * kr;
    matCable.emissiveIntensity += ((carga ? 0.2 : 0.06) - matCable.emissiveIntensity) * k;
    fase += dt * (0.25 + Math.min(1.2, Math.abs(objetivo.tasa) / 40));
    for (let i = 0; i < NE; i++) {
      curvaEnergia.getPointAt((i / NE + fase) % 1, tmp);
      pEnergia[3 * i] = tmp.x; pEnergia[3 * i + 1] = tmp.y; pEnergia[3 * i + 2] = tmp.z;
    }
    gE.attributes.position.needsUpdate = true;
    led.material.color.copy(carga && nocturna ? CIAN : objetivo.flujo === "corte" ? VERDE : new THREE.Color(0x334155));

    // Burbujas dentro de la celda
    burbujas.material.opacity += ((carga ? 0.9 : 0) - burbujas.material.opacity) * kr;
    for (let i = 0; i < NB; i++) {
      pBurbujas[3 * i + 1] += dt * 0.012 * vBurbujas[i];
      if (pBurbujas[3 * i + 1] > base + alto) pBurbujas[3 * i + 1] = base + Math.random() * 0.004;
    }
    gB.attributes.position.needsUpdate = true;

    // Chispas de gasto: salen de la parte superior del móvil
    const gastando = objetivo.flujo === "gasto";
    acumulado += gastando ? dt * (12 + Math.min(80, Math.abs(objetivo.tasa) * 6)) : 0;
    const origen = nodos.PHONE1.localToWorld(tmp.set(0, -0.012 + base + alto, 0)).clone();
    for (let i = 0; i < NG; i++) {
      if (vida[i] < 0 && acumulado >= 1) {
        acumulado -= 1;
        vida[i] = 1;
        pGasto[3 * i] = origen.x + (Math.random() - 0.5) * 0.04;
        pGasto[3 * i + 1] = origen.y;
        pGasto[3 * i + 2] = origen.z + (Math.random() - 0.5) * 0.004;
        velGasto[3 * i] = (Math.random() - 0.5) * 0.02;
        velGasto[3 * i + 1] = 0.05 + Math.random() * 0.04;
        velGasto[3 * i + 2] = (Math.random() - 0.5) * 0.02;
      }
      if (vida[i] >= 0) {
        vida[i] -= dt * 0.7;
        for (let c = 0; c < 3; c++) pGasto[3 * i + c] += velGasto[3 * i + c] * dt;
        if (vida[i] < 0) pGasto[3 * i + 1] = -10;
      }
    }
    gG.attributes.position.needsUpdate = true;

    // Pulso del suelo
    const p = (t * 0.35) % 1;
    pulso.scale.setScalar(0.04 + p * 0.26);
    pulso.material.opacity = 0.35 * (1 - p);

    dibujarPantalla(actual.nivel, objetivo.flujo, objetivo.limite);
    if (balanceo) {
      const s = new THREE.Spherical().setFromVector3(camara.position.clone().sub(controles.target));
      s.theta = azimut0 + 0.5 * Math.sin(t * 0.12);
      camara.position.setFromSpherical(s).add(controles.target);
    }
    controles.update();
    composer.render();
    etiquetas.render(escena, camara);
    requestAnimationFrame(animar);
  }
  animar();

  return {actualizar};
}
