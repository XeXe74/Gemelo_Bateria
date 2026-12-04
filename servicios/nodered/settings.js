// Configuración de Node-RED para el panel del gemelo (PAN, GDB-DIS apartado 3.8).
// Las contraseñas llegan del fichero .env como variables de entorno; aquí no se guarda ninguna.
const bcrypt = require("bcryptjs");
const fs = require("fs");

// Node-RED lee las credenciales de /data/flows_cred.json. El fichero solo contiene los nombres de las
// variables de entorno (${BUS_USUARIO} y ${BUS_CLAVE}), así que se copia desde la imagen en cada arranque.
fs.copyFileSync("/usr/src/node-red/ajustes/flows_cred.json", "/data/flows_cred.json");

const claveAdmin = process.env.PANEL_CLAVE_ADMIN || "";
const claveLector = process.env.PANEL_CLAVE_LECTOR || "";

module.exports = {
    uiPort: 1880,
    // Los flujos están en servicios/nodered/flujos, que se monta desde el repositorio, de forma
    // que los cambios hechos en el editor quedan identificados en git.
    flowFile: "flujos/flows.json",
    flowFilePretty: true,
    // Las credenciales del bus se guardan como ${BUS_USUARIO} y ${BUS_CLAVE} y se sustituyen al
    // cargar, por lo que el fichero de credenciales no necesita cifrado ni contiene secretos.
    credentialSecret: false,

    // Editor de flujos: solo el administrador (DD-07).
    adminAuth: {
        type: "credentials",
        users: function (usuario) {
            return Promise.resolve(usuario === "administrador" ? { username: usuario, permissions: "*" } : null);
        },
        authenticate: function (usuario, clave) {
            const ok = usuario === "administrador" && claveAdmin !== "" && clave === claveAdmin;
            return Promise.resolve(ok ? { username: usuario, permissions: "*" } : null);
        },
    },

    // Panel: usuario y contraseña para entrar. El acceso por rol a cada página se añadirá con el
    // panel completo (DD-07); en el gemelo mínimo hay un único usuario de consulta.
    httpNodeAuth: claveLector ? { user: "lector", pass: bcrypt.hashSync(claveLector, 8) } : undefined,

    // La foto de la aplicación (últimos valores, avisos y 48 h del nivel) se guarda en /data, en el
    // almacén «disco», para que la gráfica no se vacíe al reiniciar Node-RED. Se escribe cada 30 s.
    contextStorage: {
        default: {module: "memory"},
        disco: {module: "localfilesystem", config: {flushInterval: 30}},
    },

    // Aplicación del panel (DD-13) en /gemelo/, con la maqueta digital en /gemelo/maqueta/ para que la
    // escena 3D use su estructura. Los ficheros de la aplicación son públicos: el inicio de sesión con rol
    // se hace dentro de ella, y Node-RED no envía ningún dato ni acepta ninguna orden sin sesión (DEC-26).
    httpStatic: [
        { path: "/usr/src/node-red/app", root: "/gemelo/" },
        { path: "/maqueta", root: "/gemelo/maqueta/" },
    ],

    // Módulo crypto para el inicio de sesión de la aplicación (comparación de contraseñas y tokens, DEC-26).
    functionGlobalContext: { crypto: require("crypto") },
    exportGlobalContextKeys: false,
    logging: {
        // audit: anota los inicios de sesión en el editor (DD-06).
        console: { level: "info", metrics: false, audit: true },
    },
    editorTheme: {
        projects: { enabled: false },
        tours: false,
    },
    diagnostics: { enabled: false },
    telemetry: { enabled: false },
};
