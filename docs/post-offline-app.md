# Post: la app para lugares sin cobertura

Estado: publicado en inglés y español · 1 dic 2026
Fuentes: el caso `participatory-monitoring-app` (`main/cases.py`), las respuestas de Nestor (1 dic 2026) y el repositorio de la app, rama `develop` (hasta el 2 jul 2026), leído sin citar código.

## 0. Cómo usar este documento

- El post se publica en el blog (base de datos), no en el repo. Este archivo es solo el borrador.
- Primero cerramos el español. El inglés se escribe después a partir del texto ya aprobado.
- No se nombra el país, ni lugares, ni socios, ni el repositorio. El cliente es el Grupo Banco Mundial, como en el caso.
- La app todavía no ha salido al terreno: el post no habla de uso real.
- En los textos no se usan rayas largas. Los títulos caben en 60 caracteres.
- Un `[PENDIENTE]` sin respuesta se elimina con su frase, no se rellena.

## 1. Ficha

| Campo | ES | EN |
|---|---|---|
| Slug (igual en los dos idiomas) | `designing-an-app-for-places-with-no-signal` | `designing-an-app-for-places-with-no-signal` |
| Título | Lo que damos por hecho: una app para lugares sin cobertura (58) | What we take for granted: an app for places with no signal (58) |
| Descripción | Qué cambia al diseñar una app móvil para lugares sin conexión: sesión, envíos, reintentos, duplicados y formularios que funcionan sin red. | What changes when you design a mobile app for places with no connection: sessions, sending, retries, duplicates and forms that work offline. |
| Búsqueda objetivo | app offline-first, diseño de apps sin conexión, sincronización offline React Native | offline-first app design, offline sync React Native, mobile app with no connectivity |
| Categoría | Programación | Programming |
| Enlaces internos | caso de la app de monitoreo participativo, servicio de producto de principio a fin, Cómo trabajo | same |
| Enlaces externos | documentación de Claude Code | same |

## 2. Borrador (ES)

**Lo que damos por hecho: una app para lugares sin cobertura**

En 2026 diseñé y construí, prácticamente en solitario, una app móvil para el Grupo Banco Mundial. Sirve para que los comités de aldea comprueben sobre el terreno el estado de las obras de su comunidad: un pozo, una escuela, una letrina. Cada visita lleva sus respuestas, sus coordenadas y una foto como evidencia.

El requisito que lo cambió todo fue uno solo: tenía que funcionar sin conexión. Quien mejor sabe si una obra funciona es la comunidad que la usa, y esas comunidades suelen estar donde la cobertura falla. Una app que dependa de la red no sirve ahí.

El proyecto se detuvo antes del piloto, pero las decisiones de diseño son las mismas para cualquier app que tenga que funcionar sin red.

Al empezar parecía un requisito más. No lo era. Afecta a casi todo, y sobre todo a cosas que en una app normal ni se piensan porque la red está ahí. Este post cuenta cuáles fueron.

### Guardar no es enviar

En una app conectada, pulsar "Enviar" envía. Aquí, pulsar "Enviar" guarda el informe en el teléfono y lo pone en una cola de salida. El envío real ocurre después, cuando haya red, y puede tardar horas o días.

Eso obliga a que cada informe tenga un estado visible: en cola, enviándose, enviado o con error. Si la persona que hizo la visita no sabe qué ha llegado y qué no, deja de fiarse de la app, o hace la visita dos veces.

### Tener wifi no es tener internet

Lo fácil es enviar cuando el teléfono dice estar conectado. Pero conectado a una red no significa que haya internet: un portal cautivo, un router sin salida o un servidor caído dan la misma señal, y cada intento fallido gastaría un reintento.

Por eso la app hace dos comprobaciones. Una barata, la del sistema, para saber si merece la pena intentarlo. Y otra real antes de vaciar la cola: una petición pequeña al servidor. Si no contesta, no se envía nada y no se gasta ningún reintento.

### Reintentar, pero no siempre

Cuando un envío falla hay que decidir si vale la pena repetirlo. Un fallo de red o un error del servidor, sí: se reintenta con esperas que van creciendo, de 30 segundos a 15 minutos como máximo. Un informe que el servidor rechaza por estar mal, no: repetirlo no lo arregla, así que se marca como fallido y se muestra.

Los envíos se disparan solos: al abrir la app, al recuperar la conexión, al volver a primer plano y justo después de terminar una visita. Y nunca hay dos a la vez.

### El mismo informe, dos veces

Sin buena cobertura pasa esto: el teléfono envía el informe, el servidor lo guarda, y la respuesta se pierde por el camino. Para el teléfono, el envío falló. Lo reintenta, y el servidor recibe el mismo informe por segunda vez.

La solución es que cada informe nazca con un identificador propio en el teléfono, antes de enviarse. El servidor lo usa para reconocer lo que ya tiene y responder "ya lo tenía" en vez de crear un duplicado.

### La sesión no puede depender de la red

Lo normal es que al abrir la app se compruebe la sesión con el servidor. Sin red, esa comprobación falla, y una app normal te devolvería a la pantalla de login. Aquí eso significaría no poder trabajar en todo el día.

La sesión se restaura desde el teléfono al instante y se comprueba con el servidor en segundo plano cuando se puede. Un fallo de red no cierra la sesión. Solo la cierra el servidor, cuando dice expresamente que ya no es válida.

### El formulario también tiene que estar en el teléfono

Las encuestas se definen en el servidor y pueden cambiar. Para poder rellenarlas y validarlas sin red, la app guarda en el teléfono la definición de cada formulario y sus traducciones al inglés y al francés. Las respuestas se guardan con su valor original, no con el texto traducido, para que el idioma del teléfono no cambie los datos que llegan.

Si la app se cierra a mitad de una visita, porque se acaba la batería o el sistema la mata, el borrador se ha ido guardando solo y la visita sigue donde estaba.

### Actualizar una app que tiene datos dentro

En un servidor, una migración de base de datos se ejecuta una vez y ya está. En una app móvil, cada teléfono tiene su propia base de datos, puede saltarse versiones y puede tener informes sin enviar dentro. No se puede borrar y empezar de cero.

Cada vez que arranca, la app comprueba qué le falta a su base de datos y lo añade, sin tocar lo que ya hay.

### Lo que viene del servidor no puede pisar lo que aún no ha salido

La app también descarga del servidor las tareas asignadas. Si una tarea está marcada como completada en el teléfono pero ese cambio aún no se ha enviado, la descarga no puede devolverla a pendiente. Lo local que está por enviar manda.

### Privacidad sin red

Algunos formularios permiten informes anónimos. El anonimato se aplica en el teléfono, antes de guardar nada: la ubicación se redondea a algo más de un kilómetro, la hora se queda en la hora en punto y se quita el identificador del dispositivo. Así ni siquiera la copia local guarda el dato preciso.

### Cómo está construida

Las pantallas nunca hablan con el servidor. Siempre leen del teléfono, y un servicio de sincronización se encarga de enviar lo pendiente y traer lo nuevo. Entre medias hay repositorios con una interfaz común, de modo que el almacenamiento local y la API son piezas intercambiables.

La construí con [Claude Code](https://code.claude.com/docs/en/overview), historia de usuario por historia de usuario, con tests para cada una: la app tiene más de 280 tests automáticos.

Stack: React Native, Expo, TypeScript, SQLite, Zustand, react-hook-form, zod, Mapbox e i18next.

### Si estás en la misma situación

Si tu app tiene que funcionar donde la red no llega, piensa en el "sin conexión" desde el primer día, no como una función que se añade al final. Casi todo lo que cuenta este post sería mucho más caro de cambiar después.

El caso completo está en [App móvil offline-first para monitoreo participativo](/es/cases/participatory-monitoring-app/). Si tienes un producto así entre manos, [hablemos](/es/contact/).

## 3. Draft (EN)

**What we take for granted: an app for places with no signal**

In 2026 I designed and built, almost entirely on my own, a mobile app for the World Bank Group. It lets village committees check on site the state of their community's infrastructure: a well, a school, a latrine. Every visit carries its answers, its coordinates and a photo as evidence.

One requirement changed everything: it had to work with no connection. Nobody knows whether a piece of infrastructure works better than the community that uses it, and those communities are often where coverage fails. An app that depends on the network is no use there.

The project stopped before the pilot, but the design decisions are the same for any app that has to work without a network.

At first it looked like one more requirement. It wasn't. It touches almost everything, above all things nobody thinks about in a normal app because the network is just there. This post covers what they were.

### Saving is not sending

In a connected app, tapping "Send" sends. Here, tapping "Send" saves the report on the phone and puts it in an outbox. The real sending happens later, when there is a network, and it can take hours or days.

That means every report needs a visible status: queued, sending, sent or failed. If the person who made the visit can't tell what has arrived and what hasn't, they stop trusting the app, or they do the visit twice.

### Having wifi is not having internet

The easy option is to send when the phone says it is connected. But being connected to a network doesn't mean there is internet: a captive portal, a router with no way out or a server that is down all give the same signal, and every failed attempt would use up a retry.

So the app checks twice. A cheap check, the system's, to know whether it is worth trying. And a real one before emptying the outbox: a small request to the server. If it doesn't answer, nothing is sent and no retry is used up.

### Retry, but not always

When a send fails, you have to decide whether it is worth repeating. A network failure or a server error, yes: it is retried with growing waits, from 30 seconds up to 15 minutes at most. A report the server rejects because it is wrong, no: repeating it won't fix it, so it is marked as failed and shown.

Sending starts on its own: when the app opens, when the connection comes back, when the app returns to the foreground and right after a visit is finished. And there are never two at once.

### The same report, twice

With poor coverage this happens: the phone sends the report, the server stores it, and the response gets lost on the way back. As far as the phone knows, the send failed. It retries, and the server receives the same report a second time.

The fix is for every report to be born with its own identifier on the phone, before it is sent. The server uses it to recognise what it already has and answer "already got it" instead of creating a duplicate.

### The session can't depend on the network

Normally, opening an app checks the session with the server. With no network that check fails, and a normal app would send you back to the login screen. Here that would mean not being able to work all day.

The session is restored from the phone instantly and checked with the server in the background when possible. A network failure doesn't end the session. Only the server ends it, when it explicitly says it is no longer valid.

### The form has to be on the phone too

Surveys are defined on the server and can change. To fill them in and validate them with no network, the app keeps on the phone the definition of every form and its English and French translations. Answers are stored with their original value, not the translated text, so the phone's language never changes the data that arrives.

If the app closes in the middle of a visit, because the battery runs out or the system kills it, the draft has been saving itself and the visit picks up where it was.

### Updating an app that has data inside

On a server, a database migration runs once and that's it. In a mobile app, every phone has its own database, can skip versions and can hold reports that haven't been sent. You can't wipe it and start over.

Every time it starts, the app checks what its database is missing and adds it, without touching what is already there.

### What comes from the server can't overwrite what hasn't gone out yet

The app also downloads assigned tasks from the server. If a task is marked as done on the phone but that change hasn't been sent yet, the download can't put it back to pending. Local changes waiting to be sent win.

### Privacy with no network

Some forms allow anonymous reports. Anonymity is applied on the phone, before anything is stored: the location is rounded to just over a kilometre, the time is cut to the hour and the device identifier is removed. That way not even the local copy keeps the precise data.

### How it is built

Screens never talk to the server. They always read from the phone, and a sync service takes care of sending what is pending and fetching what is new. In between there are repositories with a shared interface, so local storage and the API are interchangeable pieces.

I built it with [Claude Code](https://code.claude.com/docs/en/overview), one user story at a time, with tests for each: the app has more than 280 automated tests.

Stack: React Native, Expo, TypeScript, SQLite, Zustand, react-hook-form, zod, Mapbox and i18next.

### If you are in the same situation

If your app has to work where the network doesn't reach, think about "offline" from day one, not as a feature added at the end. Almost everything in this post would be much more expensive to change later.

The full case is on [Offline-first mobile app for participatory monitoring](/en/cases/participatory-monitoring-app/). If you have a product like this on your hands, [let's talk](/en/contact/).

## 4. Antes de publicar

1. Nestor aprueba el español. Decidido el 1 dic 2026: sin la sección de huecos; herramienta, Claude Code.
2. Nestor revisa el inglés. Aprobado el 1 dic 2026.
3. El caso dice que pasar a la API "es un ajuste de configuración". En el repo ese interruptor ya no existe: la app siempre lee del teléfono y sincroniza. Valorar si se actualiza el caso.
4. Publicar en los dos idiomas desde el admin y enlazar el post desde el caso (`posts=` en `main/cases.py`). Hecho el 1 dic 2026.
