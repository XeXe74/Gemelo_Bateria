# Revisión del código y del despliegue (06/12/2026)

Requisitos que se verifican por inspección en el entorno de desarrollo. Se revisan `docker-compose.yml` (volúmenes,
variables y redes de cada servicio), los Dockerfile (qué código entra en cada imagen) y el código de los servicios.

| Requisito | Resultado | Qué se ha revisado |
|---|---|---|
| REQ-0240 | Cumple | Cada servicio con estado tiene su propio volumen (simulador-estado, conector-datos, modelos-datos, notificaciones-datos, nodered-datos, influxdb-datos) y ningún servicio monta el de otro. En el código de los servicios, los únicos ficheros que se abren son el estado propio del servicio de modelos (`/datos/modelos.pkl`) y la marca de salud del contenedor (`/tmp/vivo`). El servicio de decisión consulta los modelos por su API REST, y el panel consulta el histórico por la API HTTP de InfluxDB, que es la interfaz del propio servicio de histórico. El resto de la comunicación va por el bus. |
| REQ-0340 | Cumple | MOD-001 y MOD-002 se ejecutan en el contenedor `modelos` y MOD-003 en `decision`, ambos en el backend. Sus versiones se publican en la API (`GET /api/v1/modelos`), en cada recomendación (campo «modelos») y en la salud estimada, y se comparan al arrancar con las de la maqueta digital. La API solo admite consultas (`GET`) y la previsión (`POST /api/v1/modelos/MOD-001/prevision`), que no cambia los parámetros, y el panel no tiene ninguna función para editar los modelos. |
| REQ-0350 | Cumple | El fichero de uso (`data/uso`) solo se monta en el contenedor `simulador`, que es también el único que recibe la semilla de la batería (`SEED_UNIDAD`) y el único que contiene el código del activo (`sim/`, con los parámetros ocultos de `sim/parametros_bateria.json`). El simulador está solo en la red del activo. Las imágenes del conector, los modelos, la decisión y las notificaciones copian únicamente la biblioteca `gemelo/`, y ningún fichero de `servicios/` ni de `gemelo/` importa `sim`. |
