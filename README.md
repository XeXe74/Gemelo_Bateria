# Gemelo digital de la batería del móvil

Gemelo digital que decide cada noche hasta qué porcentaje se carga un iPhone 15 (80, 85, 90, 95 o 100 %) según el
consumo previsto para el día siguiente, para que la batería se degrade lo menos posible sin que el usuario se quede
sin batería. Los documentos del proyecto (concepto de operación, requisitos, diseño, interfaces, maqueta digital y
fichas de modelo) están en `documentos/`, y las decisiones tomadas, en `Registro de decisiones.md`.

## Gemelo en contenedores

El gemelo completo se levanta con Docker Compose (diseño GDB-DIS). Hace falta Docker Desktop y un fichero
`.env` con las contraseñas: cópialo de `.env.ejemplo` y cambia los valores.

```powershell
# Producción
.\herramientas\gemelo.ps1 arrancar
# Desarrollo: publica además los buses, el histórico y la API de modelos en 1883, 1884, 8086 y 8000
.\herramientas\gemelo.ps1 arrancar -Entorno desarrollo
.\herramientas\gemelo.ps1 estado
.\herramientas\gemelo.ps1 parar
# Copia de los datos en copias\ y restauración
.\herramientas\gemelo.ps1 copia
.\herramientas\gemelo.ps1 restaurar -Copia copias\produccion-AAAAMMDD-HHMM
```

El panel está en http://127.0.0.1:1880/gemelo/ y se entra con uno de los tres usuarios: `lector`, `operador` o
`administrador` (DEC-26). El editor de Node-RED está en http://127.0.0.1:1880 (usuario `administrador`). Las
contraseñas son las del `.env` (`PANEL_CLAVE_LECTOR`, `PANEL_CLAVE_OPERADOR` y `PANEL_CLAVE_ADMIN`).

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
| nodered | Panel con las páginas Estado, Operación y Administración | `servicios/nodered/` |

Si el simulador se detiene, al volver continúa desde el último punto de guardado. Para empezar el año
simulado desde el principio, borra los volúmenes con `docker compose -p gdb-produccion down -v` (se pierde
el histórico). Los flujos del panel se generan con `herramientas/panel_flujos.py`, pero también se pueden
editar en Node-RED: los cambios se guardan en `servicios/nodered/flujos/flows.json`.

Los servicios leen de la maqueta digital (`maqueta/maqueta.json`, montada de solo lectura) la salud as-built de la
batería, el umbral y el coste de su sustitución, la antelación del aviso de mantenimiento, los límites que admite el
cargador y la versión de cada modelo. Si se sustituye la batería, se añade al historial de la maqueta una entrada
con `"tipo": "sustitucion"`, `"elemento": "BAT1"`, la fecha y la salud de la batería nueva (`"salud_pct"`), y el
servicio de modelos reinicia el modelo de degradación al detectar que la salud sube.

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
   depende de las decisiones: nivel, recargas, incidentes y salud. Cada noche pregunta el tope a una política
   (un tope fijo o la regla del gemelo). El servicio del simulador usa el mismo código, paso a paso
   (`sim/activo.py`).

Así, todas las estrategias se comparan sobre exactamente los mismos días.

Otros ficheros:

- `config/rutina.yaml`: rutina del usuario, consumos por actividad (provisionales) y comportamiento de carga.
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
| `pasos.csv` | Una fila cada 15 min: actividad, nivel, carga, tope, temperatura, salud | Solo nivel, carga, temperatura y salud reportada |
| `dias.csv` | Resumen por día: consumo, recargas, incidentes | Sí (lo puede calcular) |
| `calendario.csv` | Eventos apuntados en el calendario | Sí |
| `eventos_reales.csv` | Todos los eventos, incluidos los imprevistos | No |
| `decisiones.csv` | Tope decidido cada noche | Sí |
| `ocultos.json` | Parámetros reales de degradación de la batería | No (solo para evaluar) |
