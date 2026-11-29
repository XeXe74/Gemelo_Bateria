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

## Referencias

Preger, Y., Barkholtz, H. M., Fresquez, A., Campbell, D. L., Juba, B. W., Romàn-Kustas, J., Ferreira, S. R. y
Chalamala, B. (2020). Degradation of commercial lithium-ion cells as a function of chemistry and cycling conditions.
*Journal of The Electrochemical Society, 167*(12), Artículo 120532. https://doi.org/10.1149/1945-7111/abae37

