# Post: e3-django-dynamic-forms

Estado: publicado en inglés y español · 2 dic 2026
Fuentes: el caso `e3-django-dynamic-forms` (`main/cases.py`), el README, el CHANGELOG (0.1 a 0.3.1) y el código del paquete (repositorio público, rama principal), y las respuestas de Nestor (2 dic 2026).

## 0. Cómo usar este documento

- El post se publica en el blog (base de datos), no en el repo. Este archivo es solo el borrador.
- Primero cerramos el español. El inglés se escribe después a partir del texto ya aprobado.
- Respuestas de Nestor: formato post; el paquete se usa en dos o tres proyectos internos del banco, y por eso se propuso publicarlo en pip; varios proyectos necesitaban la misma solución; sin sección de comparación con otros paquetes; lo más difícil fue hacer los modelos configurables.
- No se nombran los proyectos internos, países ni socios. El paquete y su repositorio sí, porque son públicos.
- En los textos no se usan rayas largas.

## 1. Ficha

| Campo | ES | EN |
|---|---|---|
| Slug (igual en los dos idiomas) | `dynamic-forms-in-django` | `dynamic-forms-in-django` |
| Título | e3-django-dynamic-forms: formularios dinámicos en Django | e3-django-dynamic-forms: dynamic forms in Django |
| Descripción | Por qué construí un motor de formularios dinámicos para Django: esquemas JSON, validación compartida entre web y API y modelos sustituibles. | Why I built a dynamic form engine for Django: JSON schemas, validation shared by the web and the API, and swappable models. |
| Búsqueda objetivo | e3-django-dynamic-forms, formularios dinámicos Django, formularios JSON Django | same in EN |
| Categoría | Programación | Programming |
| Enlaces internos | caso e3-django-dynamic-forms, servicio de backend Django, contacto | same |
| Enlaces externos | PyPI y GitHub del paquete, documentación de Django sobre modelos sustituibles (`AUTH_USER_MODEL`) | same |

## 2. Borrador (ES)

**e3-django-dynamic-forms: formularios dinámicos en Django**

En 2026, trabajando para el Grupo Banco Mundial, escribí `e3-django-dynamic-forms`, un motor de formularios dinámicos para Django. Hoy lo usan dos o tres proyectos internos del banco y está publicado en [PyPI](https://pypi.org/project/e3-django-dynamic-forms/) con licencia MIT y 210 tests automáticos.

No empezó como un paquete. Empezó como una pieza de un proyecto, y cuando quedó claro que varios proyectos del banco necesitaban exactamente lo mismo, se propuso sacarlo a pip para que cada uno lo instalara en vez de copiarlo. Este post cuenta qué problema resuelve, cómo está pensado y qué fue lo más difícil.

## El problema: cuestionarios que no paran de cambiar

En los programas de campo, los cuestionarios cambian constantemente: una pregunta nueva, una opción que sobra, un campo que solo tiene sentido si la respuesta anterior fue "sí". Si cada formulario es un `forms.Form` escrito a mano, cada uno de esos cambios exige un desarrollador, a veces una migración, y siempre un despliegue.

Eso tiene dos costes. El equipo del programa queda bloqueado esperando a desarrollo para cambiar una pregunta. Y el código se llena de formularios casi iguales que alguien tiene que mantener.

## La idea: el formulario es un dato

En `e3-django-dynamic-forms` un formulario no es código, es un esquema JSON guardado en la base de datos. El personal lo diseña en un constructor visual, sin tocar código ni desplegar. El servidor convierte ese esquema en formularios de Django reales, con varias páginas, y guarda cada respuesta como JSON.

Un esquema tiene esta forma:

```json
{
    "pages": [
        {
            "title": "La obra",
            "fields": [
                {"name": "works", "type": "string", "label": "¿Funciona?", "required": true, "enum": ["Sí", "No"]},
                {
                    "name": "problem",
                    "type": "string",
                    "label": "¿Qué falla?",
                    "conditions": {"logic": "AND", "rules": [{"field": "works", "operator": "equals", "value": "No"}]}
                }
            ]
        }
    ]
}
```

Los tipos de campo son pocos y concretos: texto, número, entero, sí o no, fecha, archivo y geolocalización. Los dos últimos están pensados para trabajo de campo: una foto como evidencia y las coordenadas de dónde se hizo la visita. Un campo de texto con una lista de opciones se convierte en un desplegable, o en casillas si admite varias. Y cualquier campo puede aparecer o no según respuestas anteriores, aunque estén en otra página.

## Un esquema estricto a propósito

Si el formulario lo diseña alguien que no es desarrollador, el esquema tiene que defenderse solo. Por eso el validador es estricto: no admite claves que no conoce, los nombres de campo tienen que ser únicos en todo el formulario y cada tipo solo acepta sus propios validadores. Un `min_length` en un campo numérico no se ignora en silencio: es un error que se le muestra a quien lo escribió.

Es más incómodo al principio, pero evita el peor caso: un esquema que se guarda bien, parece funcionar y falla semanas después, cuando alguien ya ha recogido datos con él.

## Una sola regla, dos caminos

Los formularios se rellenan desde la web, pero también llegan respuestas por la API REST, por ejemplo desde una app móvil. Si cada camino valida a su manera, tarde o temprano dejan pasar cosas distintas y los datos dejan de ser comparables.

En el paquete hay un único validador de esquemas y un único validador de respuestas, y los usan tanto los formularios de la web como los serializadores de la API. Una respuesta comprueba lo mismo venga de donde venga: que no traiga campos que el esquema no tiene, que estén los obligatorios, que cada valor sea del tipo correcto y que las opciones estén dentro de la lista permitida.

## Lo más difícil: que cada proyecto pueda poner sus propios modelos

Un paquete para un solo proyecto puede decidir cómo son sus modelos. Uno que van a instalar varios proyectos, no. Cada proyecto del banco tenía sus propias necesidades: relacionar un formulario con su unidad administrativa, añadir campos a la respuesta, guardar los adjuntos a su manera.

La solución fue usar el mismo patrón que Django usa para el modelo de usuario: [modelos sustituibles](https://docs.djangoproject.com/en/5.2/topics/auth/customizing/#substituting-a-custom-user-model). El paquete ofrece clases abstractas para el esquema, la respuesta y el adjunto, y cada proyecto puede declarar en sus settings que quiere usar su propia versión:

```python
# settings.py
DYNAMIC_FORMS_SCHEMA_MODEL = 'myapp.CustomFormSchema'
```

Desde fuera parece una línea. Por dentro obligó a cambiar bastante:

- Todo el código del paquete dejó de importar los modelos directamente y pasó a pedirlos con funciones como `get_form_schema_model()`, para recibir el que el proyecto haya configurado.
- Los `related_name` dejaron de ser fijos, porque dos modelos que heredan de la misma clase abstracta chocarían.
- Las migraciones tuvieron que declarar que dependen de un modelo que no se conoce hasta que el proyecto lo configura, igual que las que dependen de `AUTH_USER_MODEL`.

Y dio un bug que solo aparece al publicar un paquete. Django, al resolver un modelo sustituible, a veces entrega a las claves foráneas un objeto de referencia en vez del nombre del modelo, y el código que esperaba un texto fallaba. La versión 0.3.1 lo corrige, y además deja valores por defecto para los tres settings al arrancar la aplicación, como hace Django con `AUTH_USER_MODEL`. Así un proyecto que no quiere personalizar nada no tiene que configurar nada.

El resto también se puede cambiar desde los settings: quién cuenta como agente de campo, cómo se obtiene la unidad administrativa de un usuario, qué permisos protegen cada vista o qué plantilla base se usa. Y el estado de un formulario de varias páginas se guarda en un backend intercambiable: por defecto en la sesión, pero un proyecto puede guardarlo en caché o donde necesite.

## Por qué un paquete y no copiar el código

Cuando varios proyectos necesitan lo mismo, la tentación es copiar la carpeta. Funciona una semana. Luego un proyecto arregla un bug que los demás siguen teniendo, otro añade un tipo de campo a su manera, y al cabo de unos meses hay tres versiones que ya no se parecen.

Un paquete en pip obliga a lo contrario: una sola versión con número, un changelog que dice qué cambia y cómo migrar, y tests que protegen a todos los que lo usan. Cuando un cambio rompe algo, como renombrar un `related_name`, el changelog lo dice y explica qué hay que tocar.

## Si te sirve

Si tu proyecto Django necesita formularios que cambia gente que no programa, con validación seria y respuestas que llegan también por API, puedes instalarlo:

```bash
pip install e3-django-dynamic-forms
```

El código está en [GitHub](https://github.com/e3tools/e3-django-dynamic-forms) y el caso completo en [e3-django-dynamic-forms](/es/cases/e3-django-dynamic-forms/). Si tienes un [backend Django](/es/services/django-backend/) con un problema parecido, [hablemos](/es/contact/).

## 3. Borrador (EN)

**e3-django-dynamic-forms: dynamic forms in Django**

In 2026, while working for the World Bank Group, I wrote `e3-django-dynamic-forms`, a dynamic form engine for Django. Today two or three internal projects at the bank use it, and it is published on [PyPI](https://pypi.org/project/e3-django-dynamic-forms/) under the MIT license with 210 automated tests.

It didn't start as a package. It started as one piece of a project, and when it became clear that several of the bank's projects needed exactly the same thing, the proposal was to put it on pip so each one could install it instead of copying it. This post covers what problem it solves, how it is designed and what was hardest.

## The problem: questionnaires that never stop changing

In field programs, questionnaires change all the time: a new question, an option that is no longer needed, a field that only makes sense if the previous answer was "yes". If every form is a hand-written `forms.Form`, each of those changes needs a developer, sometimes a migration, and always a deploy.

That has two costs. The program team is blocked waiting for development to change a question. And the codebase fills up with near-identical forms that someone has to maintain.

## The idea: the form is data

In `e3-django-dynamic-forms` a form isn't code, it is a JSON schema stored in the database. Staff design it in a visual builder, without touching code or deploying. The server turns that schema into real Django forms, with several pages, and stores each response as JSON.

A schema looks like this:

```json
{
    "pages": [
        {
            "title": "The facility",
            "fields": [
                {"name": "works", "type": "string", "label": "Does it work?", "required": true, "enum": ["Yes", "No"]},
                {
                    "name": "problem",
                    "type": "string",
                    "label": "What is wrong?",
                    "conditions": {"logic": "AND", "rules": [{"field": "works", "operator": "equals", "value": "No"}]}
                }
            ]
        }
    ]
}
```

The field types are few and concrete: text, number, integer, yes or no, date, file and geolocation. The last two are meant for field work: a photo as evidence and the coordinates of where the visit took place. A text field with a list of options becomes a dropdown, or checkboxes if it allows several. And any field can show or hide depending on earlier answers, even ones on another page.

## A strict schema on purpose

If the form is designed by someone who isn't a developer, the schema has to defend itself. That is why the validator is strict: it doesn't accept keys it doesn't know, field names must be unique across the whole form and each type only accepts its own validators. A `min_length` on a number field isn't silently ignored: it is an error shown to whoever wrote it.

It is less comfortable at first, but it prevents the worst case: a schema that saves fine, seems to work and fails weeks later, once someone has already collected data with it.

## One rule, two paths

Forms are filled in on the web, but responses also arrive through the REST API, for example from a mobile app. If each path validates in its own way, sooner or later they let different things through and the data stops being comparable.

The package has a single schema validator and a single response validator, and both the web forms and the API serializers use them. A response is checked for the same things wherever it comes from: that it has no fields the schema doesn't define, that the required ones are there, that each value has the right type and that options are within the allowed list.

## The hardest part: letting each project bring its own models

A package for a single project can decide what its models look like. One that several projects will install can't. Each of the bank's projects had its own needs: linking a form to its administrative unit, adding fields to the response, storing attachments its own way.

The solution was to use the same pattern Django uses for the user model: [swappable models](https://docs.djangoproject.com/en/5.2/topics/auth/customizing/#substituting-a-custom-user-model). The package provides abstract classes for the schema, the response and the attachment, and each project can declare in its settings that it wants to use its own version:

```python
# settings.py
DYNAMIC_FORMS_SCHEMA_MODEL = 'myapp.CustomFormSchema'
```

From the outside it looks like one line. Inside, it took quite a few changes:

- All of the package's code stopped importing the models directly and started asking for them through functions like `get_form_schema_model()`, so it gets whichever one the project configured.
- The `related_name` values stopped being fixed, because two models inheriting from the same abstract class would clash.
- The migrations had to declare that they depend on a model nobody knows until the project configures it, just like the ones that depend on `AUTH_USER_MODEL`.

And it produced a bug that only shows up once you publish a package. When Django resolves a swappable model, it sometimes hands foreign keys a reference object instead of the model's name, and code that expected a string failed. Version 0.3.1 fixes it, and also sets defaults for the three settings when the application starts, as Django does with `AUTH_USER_MODEL`. That way a project that doesn't want to customise anything doesn't have to configure anything.

The rest can also be changed from the settings: who counts as a field agent, how a user's administrative unit is found, which permissions protect each view or which base template is used. And the state of a multi-page form is kept in a pluggable backend: the session by default, but a project can store it in the cache or wherever it needs.

## Why a package and not copying the code

When several projects need the same thing, the temptation is to copy the folder. That works for a week. Then one project fixes a bug the others still have, another adds a field type its own way, and a few months later there are three versions that no longer look alike.

A package on pip forces the opposite: one numbered version, a changelog that says what changes and how to migrate, and tests that protect everyone who uses it. When a change breaks something, like renaming a `related_name`, the changelog says so and explains what to update.

## If it is useful to you

If your Django project needs forms that people who don't code can change, with serious validation and responses that also arrive through an API, you can install it:

```bash
pip install e3-django-dynamic-forms
```

The code is on [GitHub](https://github.com/e3tools/e3-django-dynamic-forms) and the full case is on [e3-django-dynamic-forms](/en/cases/e3-django-dynamic-forms/). If you have a [Django backend](/en/services/django-backend/) with a similar problem, [let's talk](/en/contact/).

## 4. Antes de publicar

1. Nestor revisa el español. Aprobado el 2 dic 2026, con "lo más difícil" contado como modelos sustituibles por proyecto.
2. Comprobado el 2 dic 2026: el ejemplo de esquema pasa el validador del paquete sin errores, y un validador de otro tipo en un campo se rechaza con un mensaje.
3. Nestor revisa el inglés. Aprobado el 2 dic 2026.
4. Publicar en los dos idiomas desde el admin y enlazar el post desde el caso `e3-django-dynamic-forms` (`posts=` en `main/cases.py`). Hecho el 2 dic 2026.
