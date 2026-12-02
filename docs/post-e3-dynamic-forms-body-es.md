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
