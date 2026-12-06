# Registro de decisiones

Gemelo digital de la batería de un smartphone · Mario Tuset Gende

Este registro recoge las decisiones del proyecto en el momento en que se toman, cada una con su motivo, las
alternativas que se descartaron y los documentos a los que afecta, ya que documentar cada decisión cuando se toma
es mucho más fiable que reconstruirla al final.
Las decisiones de diseño del sistema se recogen en el documento de diseño (GDB-DIS, DD-01 a DD-15) y las de los
modelos, en sus fichas (GDB-MOD). Este registro empieza con el gemelo mínimo y recoge las decisiones posteriores,
que después se incorporan a esos documentos en su siguiente versión.

Cada decisión tiene un identificador DEC-nn, que se cita en el código y en los documentos que la aplican.

## DEC-01 · 27/11/2026 · Gemelo mínimo con una regla de decisión provisional

- **Decisión.** La primera iteración del gemelo decide con una regla sencilla: un consumo base de 45 % más lo que
  gastan de más los eventos del calendario, y el límite más bajo que deja un 20 % al final del día.
- **Motivo.** El método se recorre de forma iterativa, con un gemelo mínimo de extremo a extremo antes de ampliarlo,
  y los modelos tienen que tener su ficha antes de programarse, por lo que no podían estar listos en la primera
  iteración.
- **Alternativas descartadas.** Esperar a tener los modelos para montar el gemelo, lo que retrasaba la comprobación
  de la cadena completa.
- **Afecta a.** Código del servicio de decisión. Queda sustituida por los modelos (DEC-14 a DEC-16).

## DEC-02 · 27/11/2026 · Señal del modo Dormir para detectar la conexión nocturna

- **Decisión.** Se añade la señal PHONE1.status.sleep, que indica si el móvil está en el modo Dormir de iOS. La
  conexión nocturna es la medida en la que el móvil pasa al modo Dormir estando enchufado.
- **Motivo.** La conexión al cargador no basta: en el año de uso principal hay 69 conexiones en la franja nocturna
  que no son la de dormir, como las cargas antes de salir, y 15 noches en las que el móvil ya estaba enchufado.
- **Alternativas descartadas.** Detectar la conexión solo por la hora, que confunde esos casos.
- **Afecta a.** GDB-IDS-ACT 1.1, GDB-DIS 1.2, GDB-MAQ 1.2 y GDB-CONOPS 1.4.

## DEC-03 · 27/11/2026 · Calendario del día siguiente publicado a las 7:00

- **Decisión.** El calendario del día siguiente se publica a las 7:00, al terminar la franja nocturna, y no a las
  00:00.
- **Motivo.** La conexión nocturna se produce después de medianoche, por lo que a las 00:00 el «día siguiente»
  cambiaría antes de la decisión de esa noche.
- **Alternativas descartadas.** Publicarlo a las 00:00, como indicaba la primera versión de la especificación.
- **Afecta a.** GDB-IDS-CAL 1.1 y GDB-DIS 1.2.

## DEC-04 · 27/11/2026 · Punto de guardado del simulador

- **Decisión.** El simulador guarda su estado una vez por día simulado y al detenerse, y al reiniciarse continúa
  desde ese punto.
- **Motivo.** Tras un reinicio, el simulador empezaba de nuevo el año y sobrescribía el histórico.
- **Afecta a.** GDB-DIS 1.2.

## DEC-05 · 27/11/2026 · Tiempo real y tiempo acelerado

- **Decisión.** Se aclara que el gemelo funciona en tiempo real, ya que actúa en cuanto recibe cada dato, y que el
  tiempo acelerado solo existe porque el activo es simulado y se usa para las pruebas y la demostración.
- **Motivo.** La documentación no lo explicaba de forma explícita.
- **Afecta a.** GDB-CONOPS 1.4 y GDB-DIS 1.2.

## DEC-06 · 27/11/2026 · Datos de ciclado tomados de la figura del artículo de Sandia

- **Decisión.** El desgaste por ciclado según la ventana de carga se obtiene de la figura S1e de Preger et al.
  (2020), con un script que localiza los marcadores por su color.
- **Motivo.** Los datos brutos de Sandia solo se facilitan bajo petición.
- **Alternativas descartadas.** Solicitar los datos por correo, descartado por el usuario, y leer la figura a ojo,
  que no es reproducible.
- **Afecta a.** GDB-MOD 1.1.

## DEC-07 · 27/11/2026 · Ley de envejecimiento por calendario en forma de tabla

- **Decisión.** El envejecimiento por calendario se representa con una tabla de velocidades por temperatura y nivel
  de carga obtenida de los ensayos de WMG, en lugar de la fórmula exponencial de la primera ficha.
- **Motivo.** Se compararon cuatro formas, y la tabla obtuvo el menor error en los ensayos reservados (un 10 % de
  media, frente al 16 % de la exponencial), ya que el efecto del nivel de carga depende de la temperatura y no
  crece de forma regular.
- **Alternativas descartadas.** La fórmula exponencial y dos variantes con una curva del nivel común a todas las
  temperaturas.
- **Afecta a.** GDB-MOD 1.1.

## DEC-08 · 27/11/2026 · Magnitud del ciclado según la vida declarada por Apple

- **Decisión.** De Sandia se toma la forma del desgaste por ciclado, y su magnitud se ajusta a la vida que declara
  Apple para el iPhone 15, el 80 % de la capacidad a los 1000 ciclos completos.
- **Motivo.** Las celdas de Sandia se desgastan unas dos veces más deprisa que la batería del iPhone, y con su
  magnitud, según una estimación inicial, el modelo habría previsto unos 26 puntos de pérdida para la batería real,
  frente a los 14 reales.
- **Afecta a.** GDB-MOD 1.1.

## DEC-09 · 27/11/2026 · Ley de ciclado ajustada y modelo validado en conjunto

- **Decisión.** La ley de ciclado tiene tres parámetros que se ajustan con las tres ventanas de la figura, por lo
  que no admite una validación propia. El modelo de degradación se valida en conjunto con los ensayos reservados de
  WMG y con la batería real del iPhone, y la evaluación incluirá un análisis de sensibilidad del ciclado (±30 %).
- **Motivo.** Las leyes de dos parámetros no reproducían la ventana del 20 al 80 % (errores del 34 al 73 %).
- **Afecta a.** GDB-MOD 1.1 y la evaluación.

## DEC-10 · 27/11/2026 · Carga optimizada de iOS en el simulador

- **Decisión.** El simulador incluye la carga optimizada de iOS: mantiene el 80 % durante la noche y completa la
  carga en las dos horas anteriores a levantarse.
- **Motivo.** Es una de las cinco estrategias de la evaluación y la configuración que tenía el iPhone real, con la
  que se valida el modelo de degradación.
- **Afecta a.** La evaluación y GDB-MOD 1.1.

## DEC-11 · 27/11/2026 · Batería simulada con las leyes calibradas

- **Decisión.** La batería del simulador usa las leyes calibradas, congeladas en una copia propia, con dos factores
  ocultos de la unidad sorteados alrededor de 1 (±20 %) que el gemelo tiene que estimar.
- **Motivo.** La realidad simulada pasa a basarse en datos reales, y la copia congelada evita que cambie si se
  recalibra el modelo del gemelo.
- **Alternativas descartadas.** Mantener las leyes provisionales del simulador.
- **Afecta a.** Los resultados de las simulaciones, que se repiten con la nueva batería.

## DEC-12 · 27/11/2026 · Hábitos de carga e imprevistos en el modelo de uso

- **Decisión.** El modelo de uso supone, además de la carga en el coche y en clase, la carga de emergencia en casa y
  la carga antes de una salida larga, y simula los imprevistos como una salida de dos horas entre las 16:00 y las
  22:00.
- **Motivo.** Son hábitos que el usuario describe en el concepto de operación («salvo que se quede sin batería»), y
  sin ellos el modelo sobrestimaba los incidentes.
- **Afecta a.** GDB-MOD (MOD-001, siguiente versión).

## DEC-13 · 29/11/2026 · Datos de calibración fuera del repositorio

- **Decisión.** Los ensayos de WMG, de casi 1 GB, no se guardan en el repositorio. Un script los descarga a una
  carpeta de revisión, en la que se analizan con el antivirus antes de usarlos.
- **Motivo.** Su tamaño, y que la calibración tiene que poder repetirse en otro ordenador.
- **Afecta a.** README y `herramientas/descargar_datos.py`.

## DEC-14 · 29/11/2026 · 4000 simulaciones por noche

- **Decisión.** El modelo de uso simula cada día siguiente 4000 veces, en lugar de 1000, y el cálculo del coste del
  modelo de degradación se hace con operaciones vectorizadas.
- **Motivo.** Con 1000 simulaciones, el margen estadístico de la probabilidad (unos ±0,5 puntos) era parecido al
  riesgo aceptado (1,1 %) y generaba dudas falsas. La versión vectorizada da los mismos resultados y reduce el tiempo
  de un año simulado de 75 a 24 segundos.
- **Afecta a.** GDB-MOD (MOD-001 y MOD-002, siguiente versión).

## DEC-15 · 29/11/2026 · La respuesta del usuario se incorpora a la simulación

- **Decisión.** Cuando el usuario responde a una pregunta, el modelo de uso vuelve a simular el día siguiente sin
  imprevistos, si responde que no hará nada fuera del calendario, o con uno seguro, si responde que sí, y la decisión
  se toma con ese resultado.
- **Motivo.** Así la respuesta cambia la probabilidad con la que se decide, en lugar de elegir directamente uno de
  los límites dudosos.
- **Afecta a.** GDB-MOD (MOD-003, siguiente versión).

## DEC-16 · 29/11/2026 · Pregunta al usuario solo con una duda de 10 puntos o más

- **Decisión.** Una decisión es dudosa, y se pregunta al usuario, cuando el límite más bajo cuyo intervalo del 90 %
  baja del riesgo aceptado es al menos 10 puntos inferior al límite seguro. Con una diferencia de 5 puntos se aplica
  directamente el límite seguro.
- **Motivo.** En el año de prueba había 45 dudas, de las que 36 eran entre dos límites consecutivos, con un ahorro
  mediano de 0,009 € al responder. Con el nuevo criterio quedan unas 9 preguntas al año, en las noches en las que la
  respuesta cambia la decisión de forma apreciable.
- **Alternativas descartadas.** Preguntar en cualquier duda, que supondría una pregunta cada ocho días.
- **Afecta a.** GDB-MOD (MOD-003, siguiente versión) y GDB-REQ (REQ-0120, siguiente versión).

## DEC-17 · 29/11/2026 · Redacción de los documentos como proyecto

- **Decisión.** Los documentos no mencionan el contexto académico del proyecto ni la guía metodológica que se
  sigue: cada decisión se justifica con sus propios motivos técnicos, y las referencias al plazo o a los proyectos
  anteriores se redactan como propias del proyecto. La portada mantiene la universidad y el nombre del autor.
- **Motivo.** Los documentos describen un proyecto de ingeniería y tienen que poder leerse como tal. Citar la guía
  para justificar cada decisión no aporta nada al lector, aunque el método se siga en todo momento.
- **Alternativas descartadas.** Citar la guía como guía metodológica, que mantenía la impresión de seguir
  instrucciones.
- **Afecta a.** GDB-CONOPS 1.5, GDB-REQ 1.3, GDB-DIS 1.3, GDB-IDS-ACT 1.2, GDB-IDS-CAL 1.2, GDB-MAQ 1.3, GDB-MOD 1.2,
  README y este registro.

## DEC-18 · 03/12/2026 · Cifrado TLS en los dos buses MQTT

- **Decisión.** Las conexiones con los dos buses MQTT se cifran con TLS 1.2 o superior, con una autoridad de
  certificación propia del proyecto. Un contenedor de un solo uso la genera, junto con el certificado de cada bus, la
  primera vez que se arranca el sistema en cada instalación, y los guarda en un volumen, por lo que ni los
  certificados ni sus claves pasan por el repositorio. Los clientes comprueban que el certificado del bus está
  firmado por esa autoridad y corresponde a su nombre. Cada bus mantiene una escucha sin cifrar solo dentro de su
  contenedor, para la comprobación de salud. Se mantienen el usuario, la contraseña y las listas de control de
  acceso de cada servicio. La API de modelos y la del histórico siguen en HTTP, ya que solo son accesibles desde la
  red interna del gemelo, y el panel, desde la dirección local del ordenador.
- **Motivo.** Con credenciales sin cifrar, cualquiera que pudiera leer el tráfico obtendría las contraseñas y podría
  publicar órdenes. Aunque todo funcione en un único ordenador, el cifrado deja la interfaz preparada para un
  despliegue con el activo en otra máquina.
- **Alternativas descartadas.** Mantener el tráfico sin cifrar y documentarlo como limitación (DD-05), y usar
  certificados de una autoridad pública, que exige un dominio y no aporta nada en una red local.
- **Afecta a.** GDB-DIS (DD-05), GDB-IDS-ACT, GDB-IDS-CAL, la configuración de Mosquitto y la conexión de todos los
  servicios.

## DEC-19 · 03/12/2026 · Servicio de modelos con API REST

- **Decisión.** Los modelos de uso (MOD-001) y de degradación (MOD-002) se ejecutan en un contenedor propio, que
  aprende de las señales del bus, guarda su estado una vez por día simulado y ofrece una API REST de solo consulta
  con la versión, las entradas, las salidas y los parámetros de cada modelo, la previsión del día siguiente, la
  salud estimada y el coste de cada límite. Las respuestas tienen la forma {estado, mensaje, datos, errores} y las
  peticiones llevan una clave. El modelo de decisión (MOD-003) sigue como biblioteca dentro del servicio de
  decisión, que consulta la API. Las versiones pasan a MOD-001 v1.1 (DEC-12 y DEC-14) y MOD-003 v1.1 (DEC-15 y
  DEC-16).
- **Motivo.** Encapsular los modelos permite usarlos desde cualquier servicio sin conocer su implementación y
  cambiar su versión sin tocar el resto. La API se programa con la biblioteca estándar de Python para no añadir
  dependencias a la imagen.
- **Alternativas descartadas.** Un marco web como FastAPI, que añade dependencias sin aportar nada a cuatro
  consultas, y llevar también MOD-003 a la API, que obligaría al servicio de decisión a delegar la regla que
  justifica cada orden.
- **Afecta a.** GDB-DIS, GDB-MOD, GDB-MAQ, `docker-compose.yml` y la lista de control de acceso del bus.

## DEC-20 · 03/12/2026 · La maqueta digital como fuente de datos de los servicios

- **Decisión.** Los servicios y la simulación por lotes leen de la maqueta la salud as-built de la batería, el
  umbral y el coste de su sustitución, la antelación del aviso de mantenimiento, los límites que admite el cargador,
  su límite por defecto y la versión de cada modelo. Las sustituciones de la batería se registran en su historial,
  y el servicio de modelos lo consulta cuando la salud sube: si la sustitución está registrada, reinicia el modelo
  de degradación, y si no, avisa al administrador. Esta comprobación pasa del conector al servicio de modelos.
- **Motivo.** Así la maqueta se usa de forma efectiva en los servicios y no solo como visualización, y un cambio en
  el activo (otra batería u otro cargador) se hace en un único sitio.
- **Alternativas descartadas.** Mantener esos valores como constantes en el código.
- **Afecta a.** GDB-MAQ, GDB-DIS, `maqueta/maqueta.json` y los servicios de conector, modelos y decisión.

## DEC-21 · 03/12/2026 · Comportamiento si el servicio de modelos no responde

- **Decisión.** Cada consulta a la API tiene un tiempo máximo total de 3 s. Si de noche no hay respuesta, el servicio
  de decisión aplica el límite por defecto del cargador (100 %) y avisa al administrador, y las previsiones de la
  tarde no se reintentan durante 30 s tras un fallo. Los servicios de modelos y de decisión procesan los mensajes
  en un hilo propio, separado del hilo de red de MQTT.
- **Motivo.** En la prueba de fallo, con el contenedor de modelos detenido, la resolución del nombre del servicio
  tardaba más de 5 s y no estaba cubierta por el tiempo de espera de la consulta. Además, las previsiones se
  reintentaban con cada medida y bloqueaban el hilo de red, por lo que el bus desconectaba al servicio y la orden
  llegaba tarde. El cargador aplicaba el 100 % igualmente, pero sin aviso.
- **Alternativas descartadas.** Guardar en el servicio de decisión una copia de los modelos para estos casos, que
  duplicaría el estado aprendido.
- **Afecta a.** GDB-DIS (flujo de la decisión nocturna) y la matriz de verificación (REQ-0300).

## DEC-22 · 03/12/2026 · Nuevo criterio de validación del modelo de uso para su siguiente versión

- **Decisión.** MOD-001 v1.1 queda como «no cumple» en su validación con los 7 días reales del 26/11 al 2/12/2026:
  error absoluto medio de 16,7 puntos frente al límite de 15 de REQ-0360. A partir de la siguiente versión del
  modelo, el criterio de validación pasa a ser doble: al menos el 80 % de los días reales dentro del intervalo del
  90 % de la previsión, y un sesgo medio (previsión menos real) inferior a 5 puntos en valor absoluto. El error
  absoluto medio se sigue calculando, solo como dato.
- **Motivo.** El error de la validación viene de la variación del consumo de un día a otro, no de un sesgo: el
  sesgo medio es de −0,2 puntos y los 7 días caen dentro del intervalo del 90 %. El propio modelo supone una
  variación del consumo de cada actividad de un 25 % entre días (SIGMA_DIA), que en un día de 80 puntos son unos
  20, por lo que un error absoluto medio por debajo de 15 es más estricto que la incertidumbre que el modelo declara.
  Además, el servicio de decisión no usa la previsión puntual del consumo, sino la probabilidad de incidente, que
  depende de que el intervalo sea correcto.
- **Alternativas descartadas.** Cambiar el criterio para la versión actual, lo que haría pasar la validación
  después de ver el resultado, y mantener solo el error absoluto medio, que no mide lo que usa la decisión.
- **Afecta a.** GDB-REQ (REQ-0360), GDB-MOD (ficha de MOD-001), el informe de pruebas y
  `calibracion/validacion_mod001.py`.

## DEC-23 · 03/12/2026 · Vigilancia de los rangos de los modelos en operación

- **Decisión.** El servicio de modelos comprueba en operación los rangos de las fichas: la salida del rango nominal
  deja un aviso en el registro y la salida del rango validado envía una alarma al administrador. Para MOD-001, antes
  de aprender de cada día compara el consumo de cada actividad con su intervalo del 90 %: un consumo fuera es un
  aviso, y si en los últimos 7 días caen dentro menos del 80 %, es una alarma que obliga a revalidarlo. Para
  MOD-002, la temperatura fuera de 15 a 35 °C es un aviso; fuera de 0 a 45 °C, o por encima de 35 °C con más del
  90 % de carga, una alarma; y la salud de Ajustes fuera del intervalo del 90 % de la estimación durante 7 días
  seguidos, una alarma de revalidación. Como mucho se envía un aviso o una alarma de cada tipo al día. La versión de
  los modelos no cambia, porque sus resultados son los mismos.
- **Motivo.** Las fichas definían criterios de aviso, de alarma y de revalidación que el código no comprobaba, por lo
  que el diseño no coincidía con lo construido. El criterio de MOD-001 es el mismo que el de su validación desde
  DEC-22, aplicado a cada actividad, ya que en operación el gemelo solo ve el consumo con el móvil desconectado. En
  la simulación de 3 años, la vigilancia de MOD-001 se activa 2 días en total sin ningún cambio de rutina, y con un
  aumento del consumo del 30 % se activa a los 4 días.
- **Alternativas descartadas.** Comparar el consumo de cada día con la previsión del día anterior, que incluye las
  horas de carga que el gemelo no puede medir, y notificar al usuario, que no puede hacer nada al respecto.
- **Afecta a.** GDB-MOD (rangos y revalidación de MOD-001 y MOD-002), GDB-DIS (servicio de modelos) y la matriz de
  verificación.

## DEC-24 · 03/12/2026 · Aplicación propia para el panel, con escena 3D animada

- **Decisión.** La interfaz del panel pasa a ser una aplicación web propia (HTML, CSS y JavaScript, con Three.js
  para el 3D) en una única ventana: la escena 3D del activo en el centro y los datos y las opciones a los lados. La
  escena muestra el nivel de carga, el límite, la capacidad perdida, la temperatura y el flujo de energía (por el
  cable al cargar y saliendo del móvil al gastar). Cada pieza cuelga del nodo de la maqueta con su identificador, y
  al pulsarla muestra sus señales y modelos según la maqueta. La administración es un panel lateral de la misma
  ventana. Node-RED sigue siendo el componente del panel: sirve la aplicación en /gemelo/, le reenvía los
  mensajes del bus por un WebSocket y publica sus órdenes en los mismos temas que antes. Three.js se incluye en el
  repositorio, después de analizarlo con el antivirus, para que el panel no dependa de internet.
  El cable del cargador inteligente solo se conecta en la carga nocturna, con el modo Dormir activado, que es la
  única en la que se aplica el límite del gemelo. Las cargas de día del usuario (coche, clase o una emergencia) se
  dibujan con otro cable, rotulado «sin límite». La gráfica de las últimas 48 h la guarda Node-RED en un almacén
  de contexto en disco, para que no se vacíe al reiniciarlo.
- **Motivo.** Node-RED Dashboard coloca piezas prediseñadas en una cuadrícula, por lo que no permite una escena 3D
  como elemento central ni una presentación cuidada. La escena hace visible lo que decide el gemelo (el corte de la
  carga en el límite) y usa la maqueta de forma efectiva, no solo como figura. Una sola ventana facilita además la
  demostración, en la que un fallo provocado se ve a la vez en la escena y en la administración.
- **Alternativas descartadas.** Mantener Node-RED Dashboard con un tema oscuro y el 3D dentro de una plantilla, y
  un contenedor nuevo para la aplicación, que añadiría otro componente sin aportar nada.
- **Afecta a.** GDB-DIS (DD-13 y descripción del panel), GDB-MAQ (uso del modelo 3D en el panel) y
  `servicios/nodered`. El panel anterior se mantiene en /dashboard hasta que la aplicación cubra todas sus
  funciones.

## DEC-25 · 03/12/2026 · Servicio de notificaciones: reparto por rol, sin repeticiones y solo en el panel

- **Decisión.** El servicio de notificaciones es un contenedor Python, como el resto de servicios, que recibe los
  avisos de todos los componentes en gemelo/notificaciones/entrada. Comprueba cada aviso y lo clasifica en
  información, aviso o alarma; si el nivel no es válido lo trata como aviso y lo anota en el registro. Después lo
  reparte por rol: los avisos dirigidos al operador se publican en gemelo/notificaciones/operador, y todos, también
  los del operador, en gemelo/notificaciones/administrador, que es la vista de supervisión. Un aviso sin destino
  válido va solo al administrador. Además, no repite un mismo aviso (mismo origen, nivel, destino y texto, sin
  contar las cifras) en menos de 24 h simuladas, y al volver a publicarlo indica cuántas veces se repitió. Las
  preguntas al usuario nunca se agrupan. Cada aviso lleva el instante simulado, que es el que ve el usuario. Los
  avisos solo se muestran en el panel: tarjeta «Avisos» para el operador y «Supervisión de avisos» en la
  administración.
- **Motivo.** Sin este servicio, el panel mostraba a cualquiera todos los avisos, también los técnicos (por
  ejemplo, «el cargador no recibió la orden a tiempo»), que no le dicen nada al usuario. Sin agrupar, una
  vigilancia que sigue fallando, como un modelo fuera de rango, llenaría el panel con el mismo aviso. La
  pregunta del día ya la gestiona el servicio de decisión (una al día como mucho, pendiente hasta la decisión
  nocturna), por lo que la respuesta del usuario sigue yendo directamente a ese servicio.
- **Alternativas descartadas.** Enviar las notificaciones al móvil mediante un servicio externo (Telegram o
  similar), que haría depender el gemelo de internet y de una cuenta de terceros, y que no piden los requisitos;
  y hacer el reparto dentro de Node-RED, que mezclaría la lógica del gemelo con la interfaz.
- **Afecta a.** GDB-DIS (componente NOT y temas del bus), `servicios/notificaciones`, la lista de control de
  acceso del bus, `docker-compose.yml`, `.env.ejemplo` y la aplicación del panel. Pruebas en
  `pruebas/test_servicios.py` (REQ-0230).

## DEC-26 · 04/12/2026 · Inicio de sesión con rol dentro de la aplicación del panel

- **Decisión.** La aplicación del panel empieza con una pantalla de inicio de sesión propia, con usuario y
  contraseña. Hay tres usuarios, uno por rol del concepto de operación, con su contraseña en el fichero .env:
  el lector ve el estado, la decisión, la salud, la gráfica y los avisos del usuario, sin poder actuar; el
  operador tiene además todo lo útil del gemelo (añadir eventos, responder la pregunta del día y elegir el riesgo
  aceptado); y el administrador tiene además la administración (servicios, supervisión de avisos y registro) y el
  control de la simulación (pausa y velocidad), que no forma parte del uso real del gemelo. Node-RED comprueba la
  contraseña, entrega a la aplicación un token de sesión de 12 h, guarda el rol de cada conexión del WebSocket,
  solo le envía lo que su rol puede ver y rechaza las órdenes que su rol no puede dar. Los inicios y cierres de
  sesión, los intentos fallidos y las órdenes rechazadas se anotan en el registro de auditoría. Tras cinco intentos
  fallidos en un minuto, la conexión espera un minuto.
- **Motivo.** Una sola ventana para los tres roles (DEC-24) exige que el contenido dependa del usuario y no de la
  página. Ocultar los botones no basta, ya que la orden se podría enviar igualmente, por lo que el permiso se
  comprueba en Node-RED. Además, hasta ahora el WebSocket del panel no pedía contraseña: solo la pedía la página.
  La ventana de usuario y contraseña del navegador se descarta porque no permite cerrar la sesión ni cambiar de
  usuario.
- **Alternativas descartadas.** La autenticación básica del navegador, con una página distinta por rol, que
  rompe la ventana única; y dejar el control de la simulación al operador, que mezclaría una herramienta de prueba
  del activo simulado con el uso del gemelo.
- **Afecta a.** GDB-DIS (DD-07 y apartado 3.2), `servicios/nodered` (aplicación, flujo «Aplicación» y
  settings.js), `docker-compose.yml` y `.env.ejemplo` (PANEL_CLAVE_OPERADOR).

## DEC-27 · 04/12/2026 · Parada ordenada y consumo de recursos en la administración del panel

- **Decisión.** La administración del panel tiene un botón «Detener el gemelo», con confirmación, que publica una
  orden de parada en gemelo/sistema/parada. El conector y los servicios de modelos, decisión y notificaciones la
  atienden: guardan su estado, anotan su parada en el registro y se cierran sin que Docker los vuelva a arrancar.
  El bus, el histórico, Telegraf, el panel y el activo simulado siguen en marcha, de forma que el administrador ve
  en el panel que la parada se ha completado. Una orden de parada de hace más de 2 minutos se ignora, ya que la
  sesión persistente del bus se la entregaría a un servicio que estuviera caído al enviarla y este se pararía nada
  más volver a arrancar. El gemelo se vuelve a arrancar, y se apaga por completo, con herramientas/gemelo.ps1.
  Además, la administración muestra la CPU y la memoria de cada contenedor del despliegue y la memoria total frente
  al límite de 4 GB de REQ-0320. Node-RED los consulta cada 10 s al histórico, donde los guarda Telegraf, y solo
  se los envía a las conexiones del administrador.
- **Motivo.** El sistema debe apagarse desde un único punto, con una orden que cada servicio atiende cerrando de
  forma controlada, y exponer su propio estado (servicios, CPU, memoria y conexiones) en la administración. Que el
  panel detuviera también los contenedores exigiría darle acceso al socket de Docker, que equivale a control de
  administrador sobre el ordenador, por lo que esa parte se deja al script de operación.
- **Alternativas descartadas.** Montar el socket de Docker en Node-RED para parar los contenedores desde el panel,
  por el riesgo de seguridad; y mostrar los recursos con Grafana, que añadiría otro componente y otra interfaz.
- **Afecta a.** GDB-DIS (apartados 3.10 y 5.4: los contenedores no se detienen desde el panel),
  `gemelo/bus.py`, `servicios/nodered` y `docker-compose.yml` (variable PROYECTO del panel). Pruebas en
  `pruebas/test_servicios.py`.

## DEC-28 · 04/12/2026 · Retirada del primer panel (Node-RED Dashboard)

- **Decisión.** Se retira el primer panel, hecho con Node-RED Dashboard en /dashboard, ya que la aplicación del
  panel (DEC-24) cubre todas sus funciones: estado, decisión y salud, pregunta del día, riesgo, calendario,
  eventos, control de la simulación, servicios, avisos y registro, además del acceso por rol, la parada y el
  consumo de recursos. Del flujo antiguo solo se conservan la conexión con el bus, que publica el estado del panel
  (activo, detenido o caído), y su latido. La imagen del panel deja de instalar Node-RED Dashboard y se elimina la
  autenticación básica del navegador, que solo usaba ese panel. El único punto de acceso es /gemelo/.
- **Motivo.** Dos paneles con las mismas funciones duplican el mantenimiento y rompen el punto único de acceso
  (REQ-0410). Además, el panel antiguo no tenía acceso por rol y mostraba a cualquiera los avisos técnicos.
- **Alternativas descartadas.** Mantenerlo como panel de reserva, que obligaría a llevar las dos interfaces al día.
- **Afecta a.** GDB-DIS (DD-13 y pila tecnológica), GDB-CONOPS (figura OV-1, que nombra Node-RED Dashboard),
  `servicios/nodered`, `herramientas/panel_flujos.py`, `herramientas/gemelo.ps1` y el README.

## DEC-29 · 04/12/2026 · Histórico de cualquier intervalo en el panel

- **Decisión.** La gráfica de las últimas 48 h del panel tiene un botón «Ver histórico» que abre una ventana con el
  nivel de carga, el límite aplicado, la salud y las decisiones de cualquier intervalo del periodo simulado: 48 h,
  7 días, 30 días, todo el periodo o dos fechas a elegir. Node-RED pide los datos al histórico (InfluxDB) con una
  sola consulta y devuelve el resultado solo a la conexión que lo pidió. Para que la gráfica no dependa de la
  longitud del intervalo, el nivel se resume en unos 240 pasos (múltiplos de 15 min) con su mínimo y su máximo,
  y de las recomendaciones solo se toma la decisión de cada noche, sin la previsión de las 18:00. La salud se
  muestra como la estima el gemelo, con su intervalo del 90 %, y como la muestra el móvil. Lo pueden ver los tres
  roles, ya que solo consulta datos.
- **Motivo.** REQ-0100 pide el histórico del nivel, de la salud y de las decisiones para cualquier intervalo del
  periodo simulado, y el panel solo mostraba las últimas 48 h del nivel. Los datos ya estaban en el histórico, por
  lo que se aprovechan en lugar de cambiar el requisito.
- **Alternativas descartadas.** Reducir REQ-0100 a las últimas 48 h, que dejaría sin uso el histórico de cara al
  usuario; enviar todas las muestras del intervalo (unas 20 000 en el año), que hace lenta la ventana sin ganar
  detalle en la gráfica; y una herramienta aparte como Grafana, que rompe el punto único de acceso (REQ-0410).
- **Afecta a.** GDB-DIS (apartados 3.3, 3.8 y 6.1 y asignación de REQ-0100), `herramientas/panel_aplicacion.py`
  y la aplicación del panel.

## DEC-30 · 04/12/2026 · Monitorización de los contenedores cada 30 s y solo del propio despliegue

- **Decisión.** Telegraf guarda la CPU y la memoria de los contenedores cada 30 s en lugar de cada 10 s, solo los
  valores que muestra la administración del panel (uso de CPU y de memoria) y solo de los contenedores del propio
  despliegue, identificados por el nombre del proyecto de Docker Compose. El panel consulta los 2 últimos minutos
  en lugar del último. Además, se borra del volumen del panel la caché de npm que dejó la instalación de Node-RED
  Dashboard (unos 72 MB), que ya no se usa.
- **Motivo.** Al medir el dimensionado, el histórico de los datos del activo resultó menor de lo calculado (unos
  12 MB por año simulado), pero la monitorización guardaba ocho valores de cada contenedor cada 10 s, unos 770 000
  al día, que dependen del tiempo real, no caducan y no usaba nadie. Además, con dos despliegues arrancados a la
  vez, cada uno guardaba también los contenedores del otro. Con el cambio son unos 86 000 valores al día.
- **Alternativas descartadas.** Un cubo aparte con caducidad para estas métricas, que obliga a crearlo también en
  las instalaciones que ya existen, ya que el script de creación de los cubos solo se ejecuta la primera vez; y
  mantener la frecuencia de 10 s, que no aporta nada a una vista que se actualiza cada 10 s con valores de los
  que basta el último.
- **Afecta a.** GDB-DIS (apartado 3.1), `despliegue/telegraf/telegraf.conf`, `docker-compose.yml` (variable
  PROYECTO de Telegraf) y `herramientas/panel_aplicacion.py`.

## DEC-31 · 06/12/2026 · Diseño de la evaluación de 12 meses: oráculo y llegada al 80 %

- **Decisión.** La evaluación simula los 10 años de uso con la misma batería (la del iPhone del usuario) y cinco
  estrategias: siempre 100 %, siempre 80 %, carga optimizada de iOS, gemelo y oráculo. El oráculo es un gemelo
  «perfecto»: cada noche prueba los límites de menor a mayor sobre una copia del activo simulado, que conoce el día
  siguiente real con sus imprevistos, y aplica el primero que no da un incidente, o el 100 % si ninguno lo evita.
  Como ninguna estrategia llega al 80 % de salud dentro del año, la fecha se extrapola con la batería «real» del
  simulador, repitiendo el mismo año (niveles y temperaturas de cada paso) hasta que la salud baja del 80 %. Los
  meses ganados se miden frente a siempre 100 %, y su valor en euros, con el coste por punto de salud de la maqueta
  (109 € / 20 puntos). Se añaden dos análisis de sensibilidad: el riesgo aceptado (30 y 365 días) y la velocidad
  de degradación por ciclado de la batería real (×0,7 y ×1,3), que el gemelo no conoce.
- **Motivo.** El oráculo marca el techo de lo que podría ganar cualquier gemelo con el mismo comportamiento del
  usuario, por lo que permite saber si lo que gana el gemelo es mucho o poco. La extrapolación con la propia batería
  del simulador respeta que la degradación por calendario se frena con el tiempo, cosa que una recta no hace.
- **Alternativas descartadas.** Un oráculo que conociera todo el año, que no se diferencia del anterior porque la
  decisión de cada noche solo afecta al día siguiente; extrapolar con una recta a partir de la pérdida del año, que
  adelantaría la fecha; y usar la proyección del propio modelo de degradación, que es lo que se quiere comprobar
  (REQ-0170).
- **Afecta a.** `evaluacion/` (nuevo), `sim/simulador.py` (el oráculo recibe el activo y se devuelve la batería
  final) y el informe de pruebas.

## DEC-32 · 06/12/2026 · Escenario de cambio de rutina para medir la adaptación (OBJ-05)

- **Decisión.** La adaptación a un cambio de rutina se mide con el año principal (semilla 0) modificado: desde el
  01/02/2027, inicio del segundo cuatrimestre, el usuario comparte datos con el portátil en todas las clases, por
  lo que las de los miércoles y los viernes pasan de 2,5 a 8 %/h. El calendario no cambia. Se mide cuántos días
  tarda el modelo de uso en acercarse al nuevo consumo (a menos del 20 %), cuándo avisaría la vigilancia de su
  rango (DEC-23) y cuántos incidentes provoca el cambio.
- **Motivo.** Es un cambio verosímil en la vida del usuario y el más difícil para el gemelo, ya que no se ve en el
  calendario y solo se puede notar en lo que gasta el móvil. Cambiar solo el consumo de una actividad permite medir
  la adaptación sin mezclarla con otros efectos.
- **Alternativas descartadas.** Generar un año nuevo con la rutina cambiada, que mezclaría el cambio con otro azar
  de uso; y cambiar el horario de una actividad que ya aparece en el calendario, que el gemelo ve de inmediato y no
  exige adaptación.
- **Afecta a.** `evaluacion/cambio_rutina.py` (nuevo) y el informe de pruebas.

## DEC-33 · 06/12/2026 · Memoria del aprendizaje del modelo de uso (MOD-001 v1.2)

- **Decisión.** En la actualización bayesiana de cada consumo, la incertidumbre no baja de la que darían 10
  observaciones (varianza mínima de 0,25² / 9 en el logaritmo). Así, cada día nuevo pesa al menos una décima parte
  y el modelo recuerda, en la práctica, las 10 últimas observaciones de cada actividad. El modelo pasa a la versión
  MOD-001 v1.2 y la maqueta digital (`maqueta.json`), a la 1.5.
- **Motivo.** En el escenario de cambio de rutina (DEC-32), la vigilancia del rango avisaba en una semana, pero el
  modelo no llegaba a adaptarse en todo el año: con la actualización sin memoria, cada día nuevo pesa 1/n, por lo
  que tras 2 meses de clases un cambio apenas mueve la estimación. Al final del año estimaba 6,55 %/h en clase
  frente a 8,46 reales, y preveía 13 puntos menos de consumo los días de clase. Con la memoria, la estimación queda
  a menos del 20 % del nuevo consumo a los 59 días y el sesgo baja a −3,3 puntos.
- **Coste.** En la evaluación de 12 meses sin cambios de rutina, el gemelo gana 8,5 meses en lugar de 8,9 (7,0 a
  10,5), con los mismos incidentes (+0,5 al año, con la semilla de entonces), ya que las estimaciones varían algo más y el modelo de decisión
  es algo más prudente. La validación con las capturas reales no cambia (16,8 puntos frente a 16,7), porque usa los
  consumos iniciales. Al cambiar la versión, el servicio de modelos no carga el estado guardado de la versión
  anterior y empieza a aprender de nuevo.
- **Alternativas descartadas.** Reiniciar el modelo cuando salta la alarma de la vigilancia, que tira también lo
  aprendido de las actividades que no han cambiado; una ventana fija de días, que exige guardar las observaciones;
  y una memoria más larga (20 observaciones), que tarda 122 días en adaptarse.
- **Afecta a.** `gemelo/uso.py`, `maqueta/maqueta.json`, GDB-MOD (ficha de MOD-001) y el informe de pruebas.

## DEC-34 · 06/12/2026 · Explicación en lenguaje sencillo y aviso cuando ningún límite basta (MOD-003 v1.2)

- **Decisión.** La explicación de cada decisión se redacta en el orden en que se razona y sin términos del modelo:
  los eventos del día siguiente, con el título del calendario; el gasto previsto, aclarando que puede pasar del
  100 % porque incluye las cargas que se hacen durante el día; el límite elegido, con su probabilidad de quedarse
  sin batería fuera de casa frente al máximo aceptado y, si no es el más bajo, la del límite anterior; y el ahorro
  frente a cargar al 100 %. Además, cuando ni con el límite más alto la probabilidad queda por debajo del riesgo
  aceptado, el servicio de decisión avisa al usuario, como mucho una vez al día, para que lleve el cargador o una
  batería externa (REQ-0420, nuevo). El histórico del panel muestra también la probabilidad de cada límite en cada
  decisión. El modelo de decisión pasa a la versión MOD-003 v1.2 y la maqueta digital, a la 1.6.
- **Motivo.** En la prueba de usuario (PRU-10), el usuario no entendió por qué se elegía el límite con la
  explicación anterior (H-11), que hablaba de «riesgo aceptado» y «margen estadístico» y no decía qué eventos había
  tenido en cuenta. Esos eventos solo se veían en la tarjeta del calendario, que pasa al día siguiente a las 07:00,
  y el histórico no los mostraba ni daba la probabilidad de cada límite, por lo que REQ-0400 se cumplía solo en
  parte (H-12). Por último, una salida nocturna de 6 horas con un 9,18 % de probabilidad de incidente acabó con el
  móvil al 0 % fuera de casa sin que el usuario recibiera ningún aviso (H-13): la explicación lo decía, pero solo se
  lee si se abre el panel, y llevar el cargador es lo único que evita ese incidente.
- **Alternativas descartadas.** Construir la explicación en el panel a partir de los datos de la recomendación,
  que dejaría el histórico con el texto antiguo y repartiría la lógica entre dos sitios; avisar cada vez que se
  repite la previsión, que molestaría al usuario; y corregir en el panel que la probabilidad no siempre baje al
  subir el límite, ya que es un resultado real del modelo de uso (con un límite más bajo el usuario llega antes al
  nivel en el que carga en casa) y no un error.
- **Coste.** La lógica de la decisión no cambia, por lo que los resultados de la evaluación de 12 meses siguen
  siendo válidos. El servicio de modelos no guarda estado de MOD-003, así que el cambio de versión no borra nada.
- **Afecta a.** `gemelo/decision.py`, `servicios/decision/servicio.py`, `servicios/nodered/app/app.js`, el flujo
  del panel (histórico), `maqueta/maqueta.json`, GDB-REQ (REQ-0420), GDB-MOD (ficha de MOD-003) y el informe de
  pruebas.

## DEC-35 · 06/12/2026 · Política de sostenimiento: incidencias en GitHub, versiones etiquetadas y revalidación periódica

- **Decisión.** El sostenimiento del gemelo se organiza como recoge el plan de sostenimiento (GDB-SOS 1.0). Los
  fallos y las mejoras se gestionan con las incidencias (Issues) del repositorio en GitHub, con dos plantillas
  (`.github/ISSUE_TEMPLATE/`), una etiqueta de tipo (fallo, mejora, modelo o documentación) y otra de prioridad
  (alta, media o baja), que asigna el administrador. Cada versión del gemelo se identifica con una etiqueta de git
  (`v1.0`, `v1.1`…) y se documenta en `VERSIONES.md`, con sus cambios y las versiones de los modelos, de las imágenes
  propias y de terceros. Las actualizaciones se prueban en desarrollo, se aprueban y se despliegan completas entre
  las 09:00 y las 18:00, con una copia previa para volver atrás. Los modelos se revalidan con datos reales del
  iPhone: MOD-001 cada semana, con la captura del uso diario, MOD-002 cada mes, con la salud y los ciclos, MOD-003
  con cada versión de los otros dos, y todos cada 12 meses.
- **Motivo.** El repositorio ya está en GitHub, por lo que sus incidencias no necesitan ningún servicio más y quedan
  enlazadas con los cambios que las resuelven. La etiqueta de git y `VERSIONES.md` permiten saber qué versión está en
  producción y volver a la anterior con su copia. La captura semanal es la acción de H-01 (DEC-22), y la salud de
  Ajustes solo cambia de forma apreciable de un mes a otro.
- **Alternativas descartadas.** Un gestor de incidencias propio dentro del panel, que habría que desarrollar y
  mantener, y registrar las incidencias en un fichero del repositorio, sin estados ni avisos. Revalidar MOD-002 cada
  semana, ya que la salud se muestra como un entero y apenas cambia en una semana.
- **Coste.** Unos minutos a la semana del propietario (captura y horas de las actividades) y del administrador
  (copia, revisión del registro y validación de MOD-001). Las etiquetas de prioridad se crean una vez en GitHub.
- **Afecta a.** `VERSIONES.md`, `.github/ISSUE_TEMPLATE/` y el plan de sostenimiento (GDB-SOS).

## DEC-36 · 06/12/2026 · Integración de dos parejas de requisitos y estado según la verificación

- **Decisión.** REQ-0030 (el cargador confirma cada orden) se integra en REQ-0020, que pasa a decir que el cargador
  aplica cada orden cortando la carga en el límite y confirmándolo, y REQ-0280 (solo el servicio de decisión publica
  la orden) se integra en REQ-0270, que pasa a rechazar las conexiones sin credenciales y las publicaciones en la
  orden de cualquier otro cliente. Los identificadores retirados no se reutilizan. La especificación queda con 40
  requisitos (GDB-REQ 1.7), y cada uno lleva su estado: 39 verificados y REQ-0360 aprobado, ya que no cumple.
- **Motivo.** Con REQ-0420 la especificación tenía 42 requisitos, por encima de los 20 a 40 previstos para el
  proyecto. Cada pareja se refería al mismo componente y se verificaba con la misma prueba, por lo que unirlas no
  pierde nada que se compruebe. Además, el estado seguía como «propuesto» en todos, aunque la matriz de verificación
  (GDB-VER) ya tenía el resultado de cada uno.
- **Alternativas descartadas.** Unir REQ-0160 y REQ-0170, ya que REQ-0170 tiene una observación propia (H-02) que se
  perdería; y retirar requisitos deseables, que habría dejado sin requisito alguna capacidad del concepto de operación.
- **Coste.** Ninguno en el sistema. La evidencia de la prueba de aceptación del 06/12/2026
  (`data/pruebas/aceptacion_20261206-1515.md`) usa todavía los identificadores antiguos; la siguiente ejecución usa
  los nuevos.
- **Afecta a.** GDB-REQ 1.7, GDB-DIS 1.7 (asignación de requisitos), GDB-VER 1.1 (matriz), GDB-IDS-ACT (cita de
  REQ-0020) y `pruebas/aceptacion.py`.

## Referencias

Preger, Y., Barkholtz, H. M., Fresquez, A., Campbell, D. L., Juba, B. W., Romàn-Kustas, J., Ferreira, S. R. y
Chalamala, B. (2020). Degradation of commercial lithium-ion cells as a function of chemistry and cycling conditions.
*Journal of The Electrochemical Society, 167*(12), Artículo 120532. https://doi.org/10.1149/1945-7111/abae37

