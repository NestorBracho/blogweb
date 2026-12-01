# Post: el CRM construido con agentes

Estado: aprobado por Nestor en español e inglés · 1 dic 2026
Fuentes: el caso `mid-term-rental-crm` (`docs/home-cases.md`), la página "Cómo trabajo" (`docs/services-content.md`), las respuestas de Nestor (1 dic 2026) y la especificación de la historia 3.1 del repositorio del CRM (ejemplo y hallazgos de revisión, contados sin código ni nombres internos).

## 0. Cómo usar este documento

- El post se publica en el blog (base de datos), no en el repo. Este archivo es solo el borrador.
- Primero cerramos el español. El inglés se escribe después a partir del texto ya aprobado.
- El cliente sigue anónimo, como en el caso ("una gestora de alquiler vacacional y de media estancia"). No se cita código del cliente ni nombres internos.
- En los textos no se usan rayas largas.
- Un `[PENDIENTE]` sin respuesta se elimina con su frase, no se rellena.

## 1. Ficha

| Campo | ES | EN |
|---|---|---|
| Slug (igual en los dos idiomas) | `building-a-crm-with-ai-agents` | `building-a-crm-with-ai-agents` |
| Título | 19 historias en dos semanas: un CRM con agentes de IA | 19 stories in two weeks: how I built a CRM with AI agents |
| Descripción | Cómo construí un CRM en producción con Django y agentes de IA: especificación con BMAD, agentes con roles, revisión humana y más de 2.000 tests. | How I built a production CRM with Django and AI agents: a BMAD spec, agents with roles, human review and more than 2,000 tests. |
| Búsqueda objetivo | desarrollo con agentes de IA, método BMAD en un proyecto real, CRM con Django | AI agent software development, BMAD method case study, Django CRM |
| Categoría | Programación | Programming |
| Enlaces internos | caso del CRM, Cómo trabajo, servicio de IA en productos existentes | same |
| Enlaces externos | repositorio del método BMAD, documentación de Claude Code | same |

## 2. Borrador (ES)

**19 historias en dos semanas: así construí un CRM con agentes de IA**

Entre septiembre y noviembre de 2026 construí un CRM para una gestora de alquiler vacacional y de media estancia. Está en producción, lo sigue evolucionando el resto del equipo y tiene más de 2.000 tests automáticos. Las cinco primeras épicas, 19 historias, se implementaron en dos semanas con agentes de IA. Antes hubo un mes de especificación. Este post cuenta qué escribí yo, qué hicieron los agentes y qué cazó la revisión.

### El problema

La empresa abrió una línea de alquiler de media estancia con captación por Idealista, atendida por un equipo de seis comerciales. Un comercial con varias consultas abiertas no tenía una vista común de qué estaba pendiente, qué se había enviado ni qué esperaba respuesta. Los anuncios de Idealista y las propiedades del sistema de gestión no estaban conectados, así que sugerir un piso exigía cruzar los dos a mano.

El CRM tenía que vivir dentro del sistema de gestión que ya existía, no al lado.

### Un mes de especificación antes de la primera línea

Antes de escribir código escribí el producto con el método BMAD: PRD, arquitectura, épicas y una especificación por historia. Me llevó un mes, el doble de lo que luego tardó la implementación de las primeras épicas. Todo vive en el repositorio junto al código, así que cualquier persona o agente que llegue después sabe qué se decidió y por qué.

Un ejemplo: la historia que convierte las consultas de Idealista en leads. Las consultas llegan por correo, y la especificación decía:

- **Qué hay que construir:** un único punto de entrada para crear leads desde Idealista, alimentado en esta historia por el correo entrante. El correo, la importación por CSV que vendría después y cualquier API futura pasan por el mismo sitio.
- **Qué pasa en cada caso:** una tabla con cada situación y su respuesta. Consulta completa: lead creado, sin comercial asignado, en la primera etapa del pipeline. Sin nombre, o sin teléfono ni correo: no se crea nada y queda registrado. Firma de la notificación no válida: se rechaza antes de leer nada.
- **Qué no se hace en esta historia:** ni la cola de leads sin asignar ni la importación por CSV, que son historias propias.
- **Cuándo parar y preguntar:** si el formato del correo no deja localizar un dato obligatorio con seguridad, el agente se detiene y pregunta en lugar de adivinar.

Con eso el agente trabaja contra algo concreto, y la revisión tiene con qué comparar.

### El ritmo

Trabajo con [Claude Code](https://code.claude.com/docs/en/overview) y el [método BMAD](https://github.com/bmad-code-org/BMAD-METHOD). Un agente planifica, otro implementa y otro revisa, cada uno con sus instrucciones y solo con el contexto que necesita: subagentes, comandos propios, archivos de instrucciones y servidores MCP.

El ritmo fue de una historia al día, de la especificación a la integración, con dos o tres en paralelo de vez en cuando.

### Lo que cazó la revisión

Apruebo cada plan antes de que se ejecute y leo cada cambio antes de integrarlo. Además, cada historia pasa por cuatro revisores automáticos: uno que lee el cambio sin contexto, uno que busca casos límite, uno que busca lo que los tests no cubren y uno que contrasta el código con la especificación. La revisión encontró problemas de tres tipos.

- **De código.** En la historia de Idealista, la revisión dejó 17 correcciones. Dos ejemplos: si el teléfono no aparecía, el código podía guardar el número del anuncio como teléfono del cliente; y un punto justo después de una dirección de correo hacía que se perdiera la consulta entera.
- **De diseño.** Las reglas de tolerancia a datos imperfectos estaban dentro del lector de correo. La revisión lo detectó y las movimos al punto de entrada común, para que la importación por CSV las heredara.
- **De requisitos.** El formato del correo de Idealista se había supuesto, porque no había ningún correo real de muestra. La revisión lo marcó como bloqueante antes de salir a producción, y tenía razón: con los primeros correos reales, ninguna consulta creaba un lead. Se rehízo el lector a partir de un correo real, y la siguiente consulta de Idealista entró sola como lead en producción.

Este último es el que más me importa. Ningún test lo habría cazado, porque los tests se escribieron con el formato supuesto. Lo cazó una revisión que comparaba lo construido con lo que se sabía de verdad.

### Verificación

El módulo tiene más de 2.000 tests automáticos y la integración continua corre sobre PostgreSQL en GitHub Actions en cada cambio. Si algo no pasa, no se integra.

### Qué se construyó

- Un pipeline configurable por compañía, con tablero personal y de equipo, arrastrar y soltar, filtros y KPIs.
- Las consultas que llegan por correo desde Idealista se convierten en leads sin intervención.
- Los anuncios de Idealista se sincronizan y se concilian con el inventario real, con deduplicación y revisión manual de los casos dudosos.
- Conversación por WhatsApp desde la ficha del lead: plantillas, envío, respuestas entrantes y estado de entrega.
- Al ganar un lead de media estancia, la reserva se crea en el sistema de gestión, sin doble captura.
- Consentimiento RGPD y de marketing en cada lead: ningún mensaje sale sin él.

Stack: Python, Django, PostgreSQL, Django REST Framework, Jinja2, HTMX, WhatsApp Business API, OpenAI API, GitHub Actions y AWS.

### Si quieres hacer lo mismo

El método completo está en [Cómo trabajo](/es/how-i-work/) y el caso con todos los detalles en [CRM para alquiler de media estancia](/es/cases/mid-term-rental-crm/). Si tienes un producto al que quieres añadir algo así, o quieres que tu equipo trabaje con agentes bajo especificación y revisión, [hablemos](/es/contact/).

## 3. Draft (EN)

**19 stories in two weeks: how I built a CRM with AI agents**

Between September and November 2026 I built a CRM for a vacation and mid-term rental management company. It is in production, the rest of the team keeps evolving it, and it has more than 2,000 automated tests. The first five epics, 19 stories, were implemented in two weeks with AI agents. Before that came a month of specification. This post covers what I wrote, what the agents did and what the review caught.

### The problem

The company opened a mid-term rental line sourced through Idealista, handled by a team of six sales agents. An agent with several open inquiries had no shared view of what was pending, what had been sent or what was waiting on a reply. Idealista listings and the properties in the management system were not connected, so suggesting a flat meant cross-checking both by hand.

The CRM had to live inside the management system that already existed, not next to it.

### A month of specification before the first line of code

Before writing any code I wrote the product with the BMAD method: PRD, architecture, epics and one spec per story. It took a month, twice as long as implementing the first epics later did. Everything lives in the repository next to the code, so whoever comes later, person or agent, knows what was decided and why.

An example: the story that turns Idealista inquiries into leads. Inquiries arrive by email, and the spec said:

- **What to build:** a single entry point for creating leads from Idealista, fed in this story by inbound email. Email, the CSV import that would come later and any future API all go through the same place.
- **What happens in each case:** a table with every situation and its outcome. Complete inquiry: lead created, unassigned, in the first pipeline stage. No name, or neither phone nor email: nothing is created and it is logged. Invalid notification signature: rejected before anything is read.
- **What this story does not do:** neither the unassigned-leads queue nor the CSV import, which are stories of their own.
- **When to stop and ask:** if the email format doesn't let a required field be located with confidence, the agent stops and asks instead of guessing.

With that, the agent works against something concrete, and the review has something to compare against.

### The pace

I work with [Claude Code](https://code.claude.com/docs/en/overview) and the [BMAD method](https://github.com/bmad-code-org/BMAD-METHOD). One agent plans, another implements and another reviews, each with its own instructions and only the context it needs: subagents, custom commands, instruction files and MCP servers.

The pace was one story a day, from spec to merge, with two or three in parallel now and then.

### What the review caught

I approve every plan before it runs and read every change before it is merged. On top of that, every story goes through four automated reviewers: one that reads the change with no context, one that hunts for edge cases, one that looks for what the tests don't cover and one that checks the code against the spec. The review found three kinds of problems.

- **Code.** On the Idealista story the review left 17 fixes. Two examples: when the phone was missing, the code could store the listing number as the customer's phone; and a full stop right after an email address made the whole inquiry get lost.
- **Design.** The rules for tolerating imperfect data lived inside the email reader. The review flagged it and we moved them to the shared entry point, so the CSV import would inherit them.
- **Requirements.** The Idealista email format had been assumed, because there was no real sample email. The review marked it as a blocker before going to production, and it was right: with the first real emails, no inquiry created a lead. The reader was rebuilt from a real email, and the next Idealista inquiry arrived on its own as a lead in production.

That last one is the one I care about most. No test would have caught it, because the tests were written against the assumed format. It was caught by a review that compared what was built with what was actually known.

### Verification

The module has more than 2,000 automated tests, and continuous integration runs on PostgreSQL in GitHub Actions on every change. If something fails, it is not merged.

### What was built

- A pipeline configurable per company, with personal and team boards, drag and drop, filters and KPIs.
- Inquiries that arrive by email from Idealista become leads with no manual step.
- Idealista listings are synced and reconciled with the real inventory, with deduplication and manual review of doubtful matches.
- WhatsApp conversations from the lead's record: templates, sending, inbound replies and delivery status.
- When a mid-term lead is won, the reservation is created in the management system, with no double entry.
- GDPR and marketing consent on every lead: no message goes out without it.

Stack: Python, Django, PostgreSQL, Django REST Framework, Jinja2, HTMX, WhatsApp Business API, OpenAI API, GitHub Actions and AWS.

### If you want to do the same

The full method is on [How I work](/en/how-i-work/) and the case with every detail on [CRM for mid-term rentals, from spec to production](/en/cases/mid-term-rental-crm/). If you have a product you want to add something like this to, or you want your team to work with agents under specification and review, [let's talk](/en/contact/).

## 4. Antes de publicar

1. ~~Nestor revisa el inglés.~~ Aprobado el 1 dic 2026.
2. ~~Comprobar los enlaces externos.~~ Comprobados el 1 dic 2026 (Claude Code apunta ya a su URL canónica).
3. ~~Publicar en los dos idiomas.~~ Publicado el 1 dic 2026 en Programming. El título ES se acortó a 53 caracteres porque el campo admite 60.
4. Después: enlazar el post desde el caso del CRM y desde "Cómo trabajo" (los enlaces de casos a posts que quedaron fuera en la fase 2b).
