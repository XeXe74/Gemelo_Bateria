# Gemelo digital de la batería del móvil

Gemelo digital que decide cada noche hasta qué porcentaje se carga un iPhone 15 (80, 85, 90, 95 o 100 %) según el
consumo previsto para el día siguiente, para que la batería se degrade lo menos posible sin que el usuario se quede
sin batería. Los documentos del proyecto (concepto de operación, requisitos, diseño, interfaces, maqueta digital y
fichas de modelo) están en `documentos/`, y las decisiones tomadas, en `Registro de decisiones.md`.

## Despliegue y operación

El gemelo completo se levanta con Docker Compose (diseño GDB-DIS, apartados 3.1 y 5.4). Funciona igual en
Windows, macOS (con chip Apple o Intel) y Linux, ya que todo se ejecuta en contenedores.

### Qué hace falta

- **Docker Desktop** (Windows o macOS) o Docker Engine con el complemento Compose (Linux).
- **git**, para descargar el repositorio. En macOS, la primera vez que se escribe `git` en la Terminal el sistema
  ofrece instalarlo.
- Unos 4 GB de memoria libre (el gemelo usa unos 0,5 GB), unos 3 GB de disco para las imágenes y el puerto 1880
  libre. No hace falta instalar Python: solo se usa para las pruebas automáticas y la simulación por lotes.

### Instalación en un ordenador nuevo

1. Descargar el repositorio:
   ```bash
   git clone https://github.com/XeXe74/Gemelo_Bateria.git
   cd Gemelo_Bateria
   ```
2. Crear el fichero `.env` con las contraseñas, que no está en el repositorio:
   - En una instalación nueva, se copia `.env.ejemplo` como `.env` y se cambian todos los valores.
   - Si se va a restaurar una copia de otro ordenador, se usa **el mismo `.env` de ese ordenador**, ya que el
     histórico de la copia solo se abre con su clave (`INFLUX_TOKEN`). El `.env` se pasa a mano, por ejemplo con
     una memoria USB, y nunca por git ni por correo.
3. Arrancar (la primera vez construye las imágenes, lo que tarda unos minutos):
   - Windows: `.\herramientas\gemelo.ps1 arrancar`
   - macOS y Linux: `docker compose -p gdb-produccion up -d --build --wait`
4. Comprobar que todos los contenedores están en marcha y sanos (`healthy`) con
   `docker compose -p gdb-produccion ps`, y entrar en el panel: http://127.0.0.1:1880/gemelo/.

El panel se usa con uno de los tres usuarios: `lector`, `operador` o `administrador` (DEC-26). El editor de
Node-RED está en http://127.0.0.1:1880 (usuario `administrador`). Las contraseñas son las del `.env`
(`PANEL_CLAVE_LECTOR`, `PANEL_CLAVE_OPERADOR` y `PANEL_CLAVE_ADMIN`).

### Operación

Hay dos entornos en el mismo ordenador (DD-03): producción (`gdb-produccion`) y desarrollo (`gdb-desarrollo`),
que publica además los buses, el histórico y la API de modelos en los puertos 1883, 1884, 8086 y 8000. En Windows
se usa el script `herramientas/gemelo.ps1`, con `-Entorno desarrollo` para el segundo. En macOS y Linux se usan
directamente los mismos comandos de Docker que ejecuta el script.

| Acción | Windows | macOS y Linux |
|---|---|---|
| Arrancar | `.\herramientas\gemelo.ps1 arrancar` | `docker compose -p gdb-produccion up -d --build --wait` |
| Ver el estado | `.\herramientas\gemelo.ps1 estado` | `docker compose -p gdb-produccion ps` |
| Apagar todo | `.\herramientas\gemelo.ps1 parar` | `docker compose -p gdb-produccion stop` |
| Copia de seguridad | `.\herramientas\gemelo.ps1 copia` | Ver abajo |
| Restaurar una copia | `.\herramientas\gemelo.ps1 restaurar -Copia copias\produccion-AAAAMMDD-HHMM` | Ver abajo |

En desarrollo, los comandos de Docker llevan además `-f docker-compose.yml -f docker-compose.desarrollo.yml` y el
proyecto `gdb-desarrollo`.

- **Arranque:** Compose arranca los contenedores en orden y cada uno espera a que estén preparados los servicios de
  los que depende.
- **Parada del gemelo:** el administrador la ordena desde el panel (Administración → «Detener el gemelo»). Se paran
  el conector y los servicios de modelos, decisión y notificaciones, cada uno guardando su estado, y el bus, el
  histórico, el panel y el activo simulado siguen en marcha (DEC-27). Para volver a arrancarlos se usa «Arrancar».
- **Apagado completo:** «Apagar todo» detiene todos los contenedores en el orden inverso al de arranque. El
  simulador guarda su punto de guardado y, al volver, continúa desde él.
- **Actualización:** una versión nueva se prueba primero en desarrollo y, si funciona, se instala en producción con
  `git pull` y «Arrancar», que vuelve a construir las imágenes que han cambiado. Antes conviene hacer una copia.
- **Empezar el año simulado desde el principio:** `docker compose -p gdb-produccion down -v` borra los volúmenes,
  y con ellos el histórico. Hace falta, por ejemplo, cuando el simulador llega al final del año de uso y el panel
  muestra «Año simulado terminado». Si se quiere conservar ese año, se hace antes una copia.

### Copia de seguridad y restauración

La copia guarda en `copias/<entorno>-<fecha>` un fichero comprimido por cada volumen con datos (histórico, buses,
estado del simulador, del conector, de los modelos, de las notificaciones y del panel). Ocupa unos 7 MB y tarda
alrededor de un minuto, durante el que el gemelo se detiene para que la copia sea coherente. Las carpetas de
`copias/` no se suben al repositorio: conviene guardar la última copia y el `.env` fuera del ordenador, por ejemplo
una vez por semana. En macOS y Linux:

```bash
P=gdb-produccion
VOLUMENES="influxdb-datos influxdb-config bus-gemelo-datos bus-activo-datos simulador-estado conector-datos modelos-datos notificaciones-datos nodered-datos"

# Copia
COPIA="copias/produccion-$(date +%Y%m%d-%H%M)" && mkdir -p "$COPIA"
docker compose -p $P stop
for v in $VOLUMENES; do
  docker run --rm -v "${P}_$v:/volumen:ro" -v "$PWD/$COPIA:/copia" python:3.13.7-slim tar czf "/copia/$v.tar.gz" -C /volumen .
done
git rev-parse HEAD > "$COPIA/version_git.txt"
docker compose -p $P up -d --wait

# Restauración (también en un ordenador nuevo, tras los pasos 1 y 2 de la instalación)
COPIA="copias/produccion-AAAAMMDD-HHMM"
docker compose -p $P stop
docker compose -p $P create --build
for v in $VOLUMENES; do
  docker run --rm -v "${P}_$v:/volumen" -v "$PWD/$COPIA:/copia:ro" python:3.13.7-slim \
    sh -c "find /volumen -mindepth 1 -delete && tar xzf /copia/$v.tar.gz -C /volumen"
done
docker compose -p $P up -d --wait
```

**Si falla el ordenador** (el punto único de fallo del sistema, GDB-DIS 3.1), se instala el gemelo en otro
ordenador con los pasos de arriba, usando el `.env` guardado, y se restaura la última copia. Se pierden solo los
datos posteriores a esa copia. Mientras tanto, el cargador aplica su límite por defecto del 100 %, por lo que el
móvil se sigue cargando con normalidad.

Las conexiones con los dos buses MQTT van cifradas con TLS (DEC-18). La primera vez que se arranca, el contenedor
`certificados` crea una autoridad de certificación propia y los certificados de los buses en el volumen
`certificados`, que no se incluye en las copias porque se puede volver a generar. Para conectarse a un bus desde
fuera en el entorno de desarrollo, se copia la autoridad y se usa en el cliente MQTT (puerto 1883 para el bus del
gemelo y 1884 para el del activo, ambos con TLS):

```powershell
docker compose -p gdb-desarrollo cp mosquitto:/mosquitto/certs/ca.crt .\ca.crt
```

| Contenedor | Qué hace | Código |
|---|---|---|
| bus-activo | Bus MQTT del activo, en su propia red | `despliegue/bus-activo/` |
| simulador | Móvil, cargador y calendario simulados; lee el Excel de uso | `servicios/simulador/`, `sim/` |
| conector | Único punto de paso entre las dos redes: valida y publica las señales con V/Q/K | `servicios/conector/` |
| mosquitto | Bus MQTT del gemelo | `despliegue/bus-gemelo/` |
| influxdb, telegraf | Histórico con los cubos «bruto», «gemelo» y «registro» | `despliegue/influxdb/`, `despliegue/telegraf/` |
| modelos | Modelo de uso (MOD-001) y de degradación (MOD-002), con su API REST | `servicios/modelos/`, `gemelo/` |
| decision | Decide el límite de cada noche con el modelo de decisión (MOD-003) y pregunta al usuario si duda | `servicios/decision/`, `gemelo/` |
| notificaciones | Clasifica los avisos, los reparte por rol y agrupa los repetidos | `servicios/notificaciones/` |
| nodered | Panel: aplicación web de una sola ventana con la escena 3D, contenido según el rol e histórico | `servicios/nodered/` |

Los flujos del panel se generan con `herramientas/panel_flujos.py`. También se pueden editar en Node-RED, y los
cambios se guardan en `servicios/nodered/flujos/flows.json`, pero volver a ejecutar el script los descarta.

Los servicios leen de la maqueta digital (`maqueta/maqueta.json`, montada de solo lectura) la salud as-built de la
batería, el umbral y el coste de su sustitución, la antelación del aviso de mantenimiento, los límites que admite el
cargador y la versión de cada modelo. Si se sustituye la batería, se añade al historial de la maqueta una entrada
con `"tipo": "sustitucion"`, `"elemento": "BAT1"`, la fecha y la salud de la batería nueva (`"salud_pct"`), y el
servicio de modelos reinicia el modelo de degradación al detectar que la salud sube.

### Problemas frecuentes

Los dos primeros salieron al instalar el gemelo en un MacBook Air con chip M2 (06/12/2026).

- **«port is already allocated» al arrancar el panel:** otro programa usa el puerto 1880. Se averigua cuál con
  `docker ps --filter publish=1880` (o `lsof -nP -iTCP:1880 -sTCP:LISTEN` en macOS y Linux). Si no se puede parar,
  se añade `PUERTO_PANEL=1881` al `.env`, se vuelve a arrancar y el panel queda en http://127.0.0.1:1881/gemelo/.
- **InfluxDB no llega a estar sano (`unhealthy`) y su registro repite «config name "default" already exists»:**
  la primera configuración de InfluxDB falló y, en cada reintento, choca con la que dejó a medias. Se mira la
  causa en el registro (`docker compose -p gdb-produccion logs influxdb`), se corrige (normalmente, una variable que
  falta en el `.env`) y se empieza de cero con `docker compose -p gdb-produccion down -v`. Esto borra los datos,
  por lo que en un gemelo con histórico se restaura después la última copia.
- **Faltan los cubos «bruto» y «registro»** (`docker compose -p gdb-produccion exec influxdb influx bucket list`):
  el script `despliegue/influxdb/cubos.sh` tiene que tener permiso de ejecución, que git conserva. Si se copió el
  repositorio sin git, se le da con `chmod +x despliegue/influxdb/cubos.sh` y se empieza de cero como en el caso
  anterior.

### API del servicio de modelos

Solo es accesible desde la red del gemelo (y en `http://127.0.0.1:8000` en desarrollo). Todas las peticiones,
salvo la de salud, llevan la cabecera `Authorization: Bearer <CLAVE_API_MODELOS>`, y todas las respuestas tienen
la forma `{"estado", "mensaje", "datos", "errores"}`. La API solo consulta: no permite cambiar los modelos.

| Petición | Respuesta |
|---|---|
| `GET /api/v1/salud` | Estado del servicio, última medida recibida y versión de la maqueta |
| `GET /api/v1/modelos` | Lista de modelos con su versión |
| `GET /api/v1/modelos/MOD-001` o `MOD-002` | Ficha: versión, entradas, salidas, parámetros actuales y rangos |
| `POST /api/v1/modelos/MOD-001/prevision` | Previsión del día siguiente: consumo y probabilidad de incidente con cada límite. Cuerpo: `instante` (UTC), `nivel` y, opcionalmente, `enchufe` (UTC) e `imprevisto` (`true`, `false` o `null`) |
| `GET /api/v1/modelos/MOD-002/estimacion` | Última estimación de la salud real, con su intervalo y la fecha de llegada al 80 % |
| `GET /api/v1/modelos/MOD-002/coste` | Pérdida de salud de un día típico con cada límite, en puntos y en euros |

## Pruebas automáticas

```powershell
.venv\Scripts\python -m pytest pruebas
```

Comprueban el formato de las señales, la lectura de la maqueta, los tres modelos y la lógica de los servicios con
un bus falso (validación del conector, API de modelos, punto de guardado, decisión nocturna, preguntas y respuestas,
y el límite por defecto si el servicio de modelos no responde). La simulación por lotes del gemelo completo se
prueba con `.venv\Scripts\python -m calibracion.prueba_mod003`.

El resto de pruebas del documento «Matriz de verificación e informe de pruebas» (GDB-VER):

| Prueba | Comando | Resultado |
|---|---|---|
| Roles del panel (PRU-08), sin arrancar el sistema | `node pruebas/panel_roles.js` | En pantalla |
| Aceptación con el activo simulado (PRU-02). **Borra los datos del entorno de desarrollo** y lo arranca de cero; tarda unos 50 min. Con un argumento se eligen las fases, por ejemplo `CD` | `.venv\Scripts\python -m pruebas.aceptacion` | `data/pruebas/aceptacion_<fecha>.md` |
| Evaluación de 12 meses (PRU-06), unos 6 min | `.venv\Scripts\python -m evaluacion.doce_meses` | `data/evaluacion/resumen.md` |
| Cambio de rutina (PRU-07) | `.venv\Scripts\python -m evaluacion.cambio_rutina` | `data/evaluacion/cambio_rutina.md` |
| Prueba de usuario (PRU-10) | Guion en `pruebas/prueba_de_usuario.md` | Lo anota quien la hace |

## Datos de calibración de los modelos

Los modelos del gemelo se calibran con datos reales (documento de fichas de modelo, GDB-MOD):

| Datos | Origen | Dónde se guardan |
|---|---|---|
| Ensayos de almacenamiento de WMG (39 ficheros `.mat`, unos 1000 MB) | Zenodo, registro 14577286 (licencia CC BY 4.0) | `data/ensayos/wmg/` (fuera de git) |
| Ciclado de Sandia (figura S1e de Preger et al., 2020) | Artículo de acceso libre en OSTI | `referencias/Preger_2020_Degradation_commercial_Li-ion_cells.pdf` |
| Vida de la batería del iPhone 15 | Apple, «Rendimiento y batería del iPhone» | En el código de calibración |
| Salud, ciclos y fechas del iPhone real | Ajustes del móvil | Maqueta digital (`maqueta/maqueta.json`) |

Para repetir la calibración en otro ordenador (hace falta 7-Zip para los ficheros de WMG):

```powershell
.venv\Scripts\python herramientas\descargar_datos.py
# Analiza descargas_por_revisar\wmg con el antivirus y mueve los ficheros a data\ensayos\wmg
.venv\Scripts\python -m calibracion.wmg_calendario
.venv\Scripts\python -m calibracion.sandia_figura_s1e
.venv\Scripts\python -m calibracion.mod002
.venv\Scripts\python -m calibracion.validacion_iphone
```

Los parámetros resultantes se guardan en `gemelo/parametros/mod002.json`, y una copia congelada en
`sim/parametros_bateria.json` es la batería «real» del simulador.

## Activo simulado en dos pasos

1. **Paso 1. Generador de uso → Excel fijo** (`sim/generar_uso.py`). Inventa un año de vida del usuario
   (rutina, eventos aleatorios, imprevistos) y lo guarda en `data/uso/uso_s<semilla>.xlsx`. No depende de las
   decisiones de carga, así que se genera una vez.
2. **Paso 2. Móvil + cargador simulados** (`sim/simulador.py`). Lee el Excel fila a fila y calcula lo que sí
   depende de las decisiones: nivel, recargas, incidentes y salud. Cada noche pregunta el límite de carga a una
   política (un límite fijo o la regla del gemelo). El servicio del simulador usa el mismo código, paso a paso
   (`sim/activo.py`).

Así, todas las estrategias se comparan sobre exactamente los mismos días.

Otros ficheros:

- `config/rutina.yaml`: rutina del usuario, consumos por actividad (calibrados con las capturas de
  Ajustes → Batería) y comportamiento de carga.
- `sim/rutina.py`: genera los días concretos (bloques fijos, eventos aleatorios, calendario).
- `sim/bateria.py`: batería simulada con degradación por calendario y por ciclado (parámetros ocultos).
- `sim/run_sim.py`: lanza el paso 2 y guarda el resultado en `data/<etiqueta>/`.
- `sim/graficas.py`: gráficas de comprobación en `figuras/`.

## Uso

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# Paso 1: año principal (semilla 0) y 10 años para la evaluación (semillas 0–9)
.venv/bin/python -m sim.generar_uso --semillas 0-9

# Paso 2: batería simulada sobre el año principal
.venv/bin/python -m sim.run_sim --dias 28 --tope 100 --etiqueta prueba_28d
.venv/bin/python -m sim.run_sim --tope 100 --etiqueta anual_t100
.venv/bin/python -m sim.run_sim --tope 80 --etiqueta anual_t80
.venv/bin/python -m sim.graficas
```

En Windows, cambia `.venv/bin/` por `.venv\Scripts\`.

## Hojas del Excel de uso

| Hoja | Contenido | ¿Lo ve el gemelo? |
|---|---|---|
| Resumen | Una fila por día: horas de levantarse y acostarse, eventos, imprevistos y gasto total | No (es para revisar) |
| Uso | Una fila cada 15 min: actividad, en casa, gasto (% de la batería inicial) y temperatura sin cargar | No: le llega a través del móvil simulado |
| Calendario | Eventos apuntados | Sí |
| Imprevistos | Eventos no apuntados | No |
| Info | Semilla y configuración usadas | No |

## Ficheros generados por el paso 2

| Fichero | Contenido | ¿Lo ve el gemelo? |
|---|---|---|
| `pasos.csv` | Una fila cada 15 min: actividad, nivel, carga, límite de carga (columna `tope`), temperatura, salud | Solo nivel, carga, temperatura y salud reportada |
| `dias.csv` | Resumen por día: consumo, recargas, incidentes | Sí (lo puede calcular) |
| `calendario.csv` | Eventos apuntados en el calendario | Sí |
| `eventos_reales.csv` | Todos los eventos, incluidos los imprevistos | No |
| `decisiones.csv` | Límite de carga decidido cada noche | Sí |
| `ocultos.json` | Parámetros reales de degradación de la batería | No (solo para evaluar) |
