Entre septiembre y noviembre de 2026 construí un CRM para una gestora de alquiler vacacional y de media estancia. Está en producción, lo sigue evolucionando el resto del equipo y tiene más de 2.000 tests automáticos. Las cinco primeras épicas, 19 historias, se implementaron en dos semanas con agentes de IA. Antes hubo un mes de especificación. Este post cuenta qué escribí yo, qué hicieron los agentes y qué cazó la revisión.

## El problema

La empresa abrió una línea de alquiler de media estancia con captación por Idealista, atendida por un equipo de seis comerciales. Un comercial con varias consultas abiertas no tenía una vista común de qué estaba pendiente, qué se había enviado ni qué esperaba respuesta. Los anuncios de Idealista y las propiedades del sistema de gestión no estaban conectados, así que sugerir un piso exigía cruzar los dos a mano.

El CRM tenía que vivir dentro del sistema de gestión que ya existía, no al lado.

## Un mes de especificación antes de la primera línea

Antes de escribir código escribí el producto con el método BMAD: PRD, arquitectura, épicas y una especificación por historia. Me llevó un mes, el doble de lo que luego tardó la implementación de las primeras épicas. Todo vive en el repositorio junto al código, así que cualquier persona o agente que llegue después sabe qué se decidió y por qué.

Un ejemplo: la historia que convierte las consultas de Idealista en leads. Las consultas llegan por correo, y la especificación decía:

- **Qué hay que construir:** un único punto de entrada para crear leads desde Idealista, alimentado en esta historia por el correo entrante. El correo, la importación por CSV que vendría después y cualquier API futura pasan por el mismo sitio.
- **Qué pasa en cada caso:** una tabla con cada situación y su respuesta. Consulta completa: lead creado, sin comercial asignado, en la primera etapa del pipeline. Sin nombre, o sin teléfono ni correo: no se crea nada y queda registrado. Firma de la notificación no válida: se rechaza antes de leer nada.
- **Qué no se hace en esta historia:** ni la cola de leads sin asignar ni la importación por CSV, que son historias propias.
- **Cuándo parar y preguntar:** si el formato del correo no deja localizar un dato obligatorio con seguridad, el agente se detiene y pregunta en lugar de adivinar.

Con eso el agente trabaja contra algo concreto, y la revisión tiene con qué comparar.

## El ritmo

Trabajo con [Claude Code](https://code.claude.com/docs/en/overview) y el [método BMAD](https://github.com/bmad-code-org/BMAD-METHOD). Un agente planifica, otro implementa y otro revisa, cada uno con sus instrucciones y solo con el contexto que necesita: subagentes, comandos propios, archivos de instrucciones y servidores MCP.

El ritmo fue de una historia al día, de la especificación a la integración, con dos o tres en paralelo de vez en cuando.

## Lo que cazó la revisión

Apruebo cada plan antes de que se ejecute y leo cada cambio antes de integrarlo. Además, cada historia pasa por cuatro revisores automáticos: uno que lee el cambio sin contexto, uno que busca casos límite, uno que busca lo que los tests no cubren y uno que contrasta el código con la especificación. La revisión encontró problemas de tres tipos.

- **De código.** En la historia de Idealista, la revisión dejó 17 correcciones. Dos ejemplos: si el teléfono no aparecía, el código podía guardar el número del anuncio como teléfono del cliente; y un punto justo después de una dirección de correo hacía que se perdiera la consulta entera.
- **De diseño.** Las reglas de tolerancia a datos imperfectos estaban dentro del lector de correo. La revisión lo detectó y las movimos al punto de entrada común, para que la importación por CSV las heredara.
- **De requisitos.** El formato del correo de Idealista se había supuesto, porque no había ningún correo real de muestra. La revisión lo marcó como bloqueante antes de salir a producción, y tenía razón: con los primeros correos reales, ninguna consulta creaba un lead. Se rehízo el lector a partir de un correo real, y la siguiente consulta de Idealista entró sola como lead en producción.

Este último es el que más me importa. Ningún test lo habría cazado, porque los tests se escribieron con el formato supuesto. Lo cazó una revisión que comparaba lo construido con lo que se sabía de verdad.

## Verificación

El módulo tiene más de 2.000 tests automáticos y la integración continua corre sobre PostgreSQL en GitHub Actions en cada cambio. Si algo no pasa, no se integra.

## Qué se construyó

- Un pipeline configurable por compañía, con tablero personal y de equipo, arrastrar y soltar, filtros y KPIs.
- Las consultas que llegan por correo desde Idealista se convierten en leads sin intervención.
- Los anuncios de Idealista se sincronizan y se concilian con el inventario real, con deduplicación y revisión manual de los casos dudosos.
- Conversación por WhatsApp desde la ficha del lead: plantillas, envío, respuestas entrantes y estado de entrega.
- Al ganar un lead de media estancia, la reserva se crea en el sistema de gestión, sin doble captura.
- Consentimiento RGPD y de marketing en cada lead: ningún mensaje sale sin él.

Stack: Python, Django, PostgreSQL, Django REST Framework, Jinja2, HTMX, WhatsApp Business API, OpenAI API, GitHub Actions y AWS.

## Si quieres hacer lo mismo

El método completo está en [Cómo trabajo](/es/how-i-work/) y el caso con todos los detalles en [CRM para alquiler de media estancia](/es/cases/mid-term-rental-crm/). Si tienes un producto al que quieres añadir algo así, o quieres que tu equipo trabaje con agentes bajo especificación y revisión, [hablemos](/es/contact/).
