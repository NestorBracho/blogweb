En 2026 diseñé y construí, prácticamente en solitario, una app móvil para el Grupo Banco Mundial. Sirve para que los comités de aldea comprueben sobre el terreno el estado de las obras de su comunidad: un pozo, una escuela, una letrina. Cada visita lleva sus respuestas, sus coordenadas y una foto como evidencia.

El requisito que lo cambió todo fue uno solo: tenía que funcionar sin conexión. Quien mejor sabe si una obra funciona es la comunidad que la usa, y esas comunidades suelen estar donde la cobertura falla. Una app que dependa de la red no sirve ahí.

El proyecto se detuvo antes del piloto, pero las decisiones de diseño son las mismas para cualquier app que tenga que funcionar sin red.

Al empezar parecía un requisito más. No lo era. Afecta a casi todo, y sobre todo a cosas que en una app normal ni se piensan porque la red está ahí. Este post cuenta cuáles fueron.

## Guardar no es enviar

En una app conectada, pulsar "Enviar" envía. Aquí, pulsar "Enviar" guarda el informe en el teléfono y lo pone en una cola de salida. El envío real ocurre después, cuando haya red, y puede tardar horas o días.

Eso obliga a que cada informe tenga un estado visible: en cola, enviándose, enviado o con error. Si la persona que hizo la visita no sabe qué ha llegado y qué no, deja de fiarse de la app, o hace la visita dos veces.

## Tener wifi no es tener internet

Lo fácil es enviar cuando el teléfono dice estar conectado. Pero conectado a una red no significa que haya internet: un portal cautivo, un router sin salida o un servidor caído dan la misma señal, y cada intento fallido gastaría un reintento.

Por eso la app hace dos comprobaciones. Una barata, la del sistema, para saber si merece la pena intentarlo. Y otra real antes de vaciar la cola: una petición pequeña al servidor. Si no contesta, no se envía nada y no se gasta ningún reintento.

## Reintentar, pero no siempre

Cuando un envío falla hay que decidir si vale la pena repetirlo. Un fallo de red o un error del servidor, sí: se reintenta con esperas que van creciendo, de 30 segundos a 15 minutos como máximo. Un informe que el servidor rechaza por estar mal, no: repetirlo no lo arregla, así que se marca como fallido y se muestra.

Los envíos se disparan solos: al abrir la app, al recuperar la conexión, al volver a primer plano y justo después de terminar una visita. Y nunca hay dos a la vez.

## El mismo informe, dos veces

Sin buena cobertura pasa esto: el teléfono envía el informe, el servidor lo guarda, y la respuesta se pierde por el camino. Para el teléfono, el envío falló. Lo reintenta, y el servidor recibe el mismo informe por segunda vez.

La solución es que cada informe nazca con un identificador propio en el teléfono, antes de enviarse. El servidor lo usa para reconocer lo que ya tiene y responder "ya lo tenía" en vez de crear un duplicado.

## La sesión no puede depender de la red

Lo normal es que al abrir la app se compruebe la sesión con el servidor. Sin red, esa comprobación falla, y una app normal te devolvería a la pantalla de login. Aquí eso significaría no poder trabajar en todo el día.

La sesión se restaura desde el teléfono al instante y se comprueba con el servidor en segundo plano cuando se puede. Un fallo de red no cierra la sesión. Solo la cierra el servidor, cuando dice expresamente que ya no es válida.

## El formulario también tiene que estar en el teléfono

Las encuestas se definen en el servidor y pueden cambiar. Para poder rellenarlas y validarlas sin red, la app guarda en el teléfono la definición de cada formulario y sus traducciones al inglés y al francés. Las respuestas se guardan con su valor original, no con el texto traducido, para que el idioma del teléfono no cambie los datos que llegan.

Si la app se cierra a mitad de una visita, porque se acaba la batería o el sistema la mata, el borrador se ha ido guardando solo y la visita sigue donde estaba.

## Actualizar una app que tiene datos dentro

En un servidor, una migración de base de datos se ejecuta una vez y ya está. En una app móvil, cada teléfono tiene su propia base de datos, puede saltarse versiones y puede tener informes sin enviar dentro. No se puede borrar y empezar de cero.

Cada vez que arranca, la app comprueba qué le falta a su base de datos y lo añade, sin tocar lo que ya hay.

## Lo que viene del servidor no puede pisar lo que aún no ha salido

La app también descarga del servidor las tareas asignadas. Si una tarea está marcada como completada en el teléfono pero ese cambio aún no se ha enviado, la descarga no puede devolverla a pendiente. Lo local que está por enviar manda.

## Privacidad sin red

Algunos formularios permiten informes anónimos. El anonimato se aplica en el teléfono, antes de guardar nada: la ubicación se redondea a algo más de un kilómetro, la hora se queda en la hora en punto y se quita el identificador del dispositivo. Así ni siquiera la copia local guarda el dato preciso.

## Cómo está construida

Las pantallas nunca hablan con el servidor. Siempre leen del teléfono, y un servicio de sincronización se encarga de enviar lo pendiente y traer lo nuevo. Entre medias hay repositorios con una interfaz común, de modo que el almacenamiento local y la API son piezas intercambiables.

La construí con [Claude Code](https://code.claude.com/docs/en/overview), historia de usuario por historia de usuario, con tests para cada una: la app tiene más de 280 tests automáticos.

Stack: React Native, Expo, TypeScript, SQLite, Zustand, react-hook-form, zod, Mapbox e i18next.

## Si estás en la misma situación

Si tu app tiene que funcionar donde la red no llega, piensa en el "sin conexión" desde el primer día, no como una función que se añade al final. Casi todo lo que cuenta este post sería mucho más caro de cambiar después.

El caso completo está en [App móvil offline-first para monitoreo participativo](/es/cases/participatory-monitoring-app/). Si tienes un producto así entre manos, [hablemos](/es/contact/).
