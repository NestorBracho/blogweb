# Post: SQLite en producción con Django

Estado: publicado en inglés y español · 2 dic 2026
Fuentes: ADR 1 (SQLite en producción), ADR 2 (una sola VM gratuita), ADR 5 (copias en Google Drive), `config/settings.py`, `deploy/backup.sh`, `deploy/update.sh`, `deploy/README.md` (paso 8), el historial de git (commit del 27 sep 2026 que quita Celery, Redis y S3) y las respuestas de Nestor (2 dic 2026).

## 0. Cómo usar este documento

- El post se publica en el blog (base de datos), no en el repo. Este archivo es solo el borrador.
- Primero cerramos el español. El inglés se escribe después a partir del texto ya aprobado.
- Respuestas de Nestor: nunca ha visto "database is locked" en producción; sí ha restaurado una copia; el tráfico no se publica; se cuenta la retirada de Celery y S3.
- No se publica la ruta del admin ni datos del servidor (IP, usuario, rutas que no estén ya en el repo público).
- En los textos no se usan rayas largas.

## 1. Ficha

| Campo | ES | EN |
|---|---|---|
| Slug (igual en los dos idiomas) | `sqlite-in-production-with-django` | `sqlite-in-production-with-django` |
| Título | SQLite en producción con Django: la configuración que uso | SQLite in production with Django: the setup I use |
| Descripción | Cómo funciona este sitio Django con SQLite en producción: WAL, transacciones IMMEDIATE, copias sin parar el servidor y cuándo pasaría a PostgreSQL. | How this Django site runs on SQLite in production: WAL, IMMEDIATE transactions, backups without downtime and when I would move to PostgreSQL. |
| Búsqueda objetivo | SQLite en producción Django, database is locked Django Gunicorn, SQLite WAL Django | same in EN |
| Categoría | Programación | Programming |
| Enlaces internos | caso "Este sitio", servicio de backend Django, contacto | same |
| Enlaces externos | documentación de Django sobre SQLite, documentación de SQLite sobre WAL | same |

## 2. Borrador (ES)

**SQLite en producción con Django: la configuración que uso**

Este sitio está hecho con Django y su base de datos en producción es SQLite. No es un prototipo ni una demo: es la web desde la que trabajo como freelance, con su blog, su formulario de contacto y su admin. Funciona así desde septiembre de 2026 en una máquina virtual gratuita con 1 GB de RAM.

La reacción habitual es "SQLite está bien para desarrollo, pero en producción da 'database is locked'". Con la configuración por defecto, puede pasar. Con cuatro ajustes, no me ha pasado nunca. Este post cuenta cuáles son, cómo hago las copias de seguridad y en qué momento dejaría SQLite.

## Por qué no PostgreSQL

Un blog es casi todo lectura. Las escrituras son pocas: un post nuevo desde el admin, una solicitud de contacto, una suscripción. Para esa carga, un servidor de base de datos aparte no aporta nada y cuesta bastante:

- En una máquina de 1 GB de RAM, PostgreSQL compite por memoria con la propia aplicación.
- Es un servicio más que actualizar, asegurar, ajustar y copiar.
- Con SQLite, la base de datos entera es un fichero. Copiarla, restaurarla o llevármela a mi portátil para probar algo es trivial.

## Menos piezas, no solo menos base de datos

La versión anterior del sitio vivía en AWS: Lightsail para la aplicación, S3 para los ficheros estáticos y las imágenes, y Celery con Redis y su planificador de tareas. Ya usaba SQLite, pero rodeada de piezas que un blog personal no necesita.

Al mudarme a una sola VM gratuita quité todo eso:

- **S3** dejó de hacer falta. Los ficheros estáticos los sirve WhiteNoise desde la propia aplicación y las imágenes subidas las sirve nginx desde el disco. Cloudflare delante cachea ambos, así que la VM apenas sirve tráfico repetido.
- **Celery, Redis y el planificador** salieron del proyecto. Lo único periódico que queda son las copias de seguridad, y para eso basta una línea en el `crontab`.

El resultado es una aplicación Django, Gunicorn, nginx y un fichero SQLite. Menos procesos en memoria, menos credenciales y menos cosas que se pueden romper a las tres de la mañana.

## Los cuatro ajustes que evitan "database is locked"

El problema real de SQLite con Django en producción no es la velocidad, es la concurrencia. Gunicorn arranca varios procesos (aquí, dos) y cada uno abre su propia conexión al mismo fichero. Si dos intentan escribir a la vez con la configuración por defecto, uno de ellos puede fallar al instante.

Esta es la configuración de `DATABASES` en `settings.py`:

```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': env('SQLITE_PATH'),
        'OPTIONS': {
            'init_command': 'PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;',
            'timeout': 20,
            'transaction_mode': 'IMMEDIATE',
        },
    }
}
```

Qué hace cada línea:

- **`journal_mode=WAL`**. En el modo por defecto, mientras alguien escribe nadie puede leer. Con [WAL (write-ahead log)](https://sqlite.org/wal.html), las escrituras van a un fichero aparte y los lectores siguen leyendo la versión anterior sin esperar. En un sitio que casi solo lee, esto es lo que más se nota.
- **`synchronous=NORMAL`**. Con WAL, este nivel es seguro: una caída de la máquina puede perder la última transacción confirmada, pero no corrompe la base de datos. A cambio, cada escritura no tiene que esperar a que el disco confirme.
- **`transaction_mode='IMMEDIATE'`**. Por defecto, una transacción empieza leyendo y solo pide el bloqueo de escritura cuando llega a la primera escritura. Si otra conexión ya lo tiene, SQLite no puede esperar sin arriesgar un interbloqueo, así que falla en el acto, ignorando el timeout. Con `IMMEDIATE`, la transacción pide el bloqueo desde el principio, y si está ocupado, espera. Esta opción [existe en Django desde la versión 5.1](https://docs.djangoproject.com/en/5.2/ref/databases/#sqlite-transaction-behavior).
- **`timeout: 20`**. Cuánto espera una conexión por el bloqueo antes de rendirse. Las escrituras de un blog duran milisegundos, así que veinte segundos es un margen muy amplio.

Con WAL e `IMMEDIATE` juntos, los lectores no esperan nunca y los escritores hacen cola en vez de fallar. En producción no he visto ni un "database is locked".

## Copias de seguridad sin parar el sitio

Copiar el fichero con `cp` mientras la aplicación escribe puede dar una copia inconsistente. SQLite tiene su propio mecanismo para esto: el comando `.backup`, que hace una copia coherente aunque el sitio siga atendiendo peticiones.

Cada noche, un script:

1. Copia la base de datos con `sqlite3 .backup` y la comprime. Comprimida ocupa unos 50 KB.
2. Empaqueta las imágenes subidas, unos 6 MB.
3. Guarda catorce días en el servidor y sube a Google Drive lo que aún no esté allí, donde guarda treinta días.
4. Si algún paso falla, me manda un email.

La copia fuera del servidor importa: si la máquina desaparece, las copias que vivían en su disco desaparecen con ella. Recuperarse es crear una máquina nueva siguiendo la guía del repositorio, descargar la última copia, comprobarla con `PRAGMA integrity_check` y ponerla en su sitio. Lo he hecho, y es tan simple como suena: con un fichero, restaurar es copiar un fichero.

## Una copia antes de cada migración

Las copias nocturnas protegen de perder la máquina. Pero el riesgo más habitual en un despliegue es otro: una migración que sale mal.

Por eso el script de despliegue, antes de ejecutar `migrate`, comprueba si hay migraciones pendientes. Si las hay, copia la base de datos, verifica la copia con `PRAGMA quick_check` y solo entonces migra. Si la copia falla, el despliegue se deshace sin tocar nada. Guarda las cinco últimas copias de este tipo, con la fecha y el commit en el nombre, así que deshacer una migración es restaurar el fichero de antes.

## Lo que SQLite no hace

Esta configuración tiene límites, y conviene tenerlos claros:

- **Las escrituras van de una en una.** Para un blog da igual. Para una aplicación con muchos usuarios escribiendo a la vez, no.
- **No escala a varios servidores.** El fichero vive en un disco y solo los procesos de esa máquina pueden usarlo. Si necesitara dos servidores de aplicación detrás de un balanceador, SQLite dejaría de servir.
- **La máquina es un punto único de fallo.** Para una web personal es aceptable, porque recuperarse lleva poco tiempo y las copias están fuera.

Pasaría a PostgreSQL en dos casos: si necesitara más de un servidor de aplicación, o si empezaran a aparecer esperas por el bloqueo en los logs. El cambio sería pequeño, porque el código solo habla con la base de datos a través del ORM de Django: es cambiar la configuración y migrar los datos.

## Si estás valorando lo mismo

Si tu aplicación Django es sobre todo de lectura, vive en un solo servidor y no tiene picos de escritura concurrente, SQLite en producción es una opción seria, no un atajo. Lo importante es no usarla con la configuración por defecto: WAL, `IMMEDIATE`, un timeout razonable y copias con `.backup`.

El sitio entero está contado en [Este sitio](/es/cases/this-site/). Si tienes un [backend Django](/es/services/django-backend/) que quieres simplificar o llevar a producción, [hablemos](/es/contact/).

## 3. Borrador (EN)

**SQLite in production with Django: the setup I use**

This site is built with Django and its production database is SQLite. It isn't a prototype or a demo: it is the site I work from as a freelancer, with its blog, its contact form and its admin. It has run this way since September 2026 on a free virtual machine with 1 GB of RAM.

The usual reaction is "SQLite is fine for development, but in production you get 'database is locked'". With the default settings, you can. With four settings, I never have. This post covers what they are, how I back it up and when I would leave SQLite.

## Why not PostgreSQL

A blog is almost all reads. Writes are few: a new post from the admin, a contact request, a sign-up. For that load a separate database server adds nothing and costs quite a lot:

- On a machine with 1 GB of RAM, PostgreSQL competes for memory with the application itself.
- It is one more service to update, secure, tune and back up.
- With SQLite the whole database is one file. Copying it, restoring it or taking it to my laptop to try something is trivial.

## Fewer pieces, not just a smaller database

The previous version of the site lived on AWS: Lightsail for the application, S3 for static files and images, and Celery with Redis and its task scheduler. It already used SQLite, but surrounded by pieces a personal blog doesn't need.

When I moved to a single free VM I removed all of that:

- **S3** was no longer needed. WhiteNoise serves static files from the application itself and nginx serves uploaded images from disk. Cloudflare in front caches both, so the VM barely serves repeat traffic.
- **Celery, Redis and the scheduler** left the project. The only periodic job left is the backup, and one line in the `crontab` is enough for that.

The result is a Django application, Gunicorn, nginx and one SQLite file. Fewer processes in memory, fewer credentials and fewer things that can break at three in the morning.

## The four settings that prevent "database is locked"

The real problem with SQLite and Django in production isn't speed, it's concurrency. Gunicorn starts several processes (two, here) and each opens its own connection to the same file. If two try to write at the same time with the default settings, one of them can fail on the spot.

This is the `DATABASES` setting in `settings.py`:

```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': env('SQLITE_PATH'),
        'OPTIONS': {
            'init_command': 'PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;',
            'timeout': 20,
            'transaction_mode': 'IMMEDIATE',
        },
    }
}
```

What each line does:

- **`journal_mode=WAL`**. In the default mode, nobody can read while someone is writing. With [WAL (write-ahead log)](https://sqlite.org/wal.html), writes go to a separate file and readers keep reading the previous version without waiting. On a site that almost only reads, this is what makes the biggest difference.
- **`synchronous=NORMAL`**. With WAL this level is safe: a machine crash can lose the last committed transaction, but it doesn't corrupt the database. In exchange, each write doesn't have to wait for the disk to confirm.
- **`transaction_mode='IMMEDIATE'`**. By default a transaction starts by reading and only asks for the write lock when it reaches its first write. If another connection already holds it, SQLite can't wait without risking a deadlock, so it fails at once and ignores the timeout. With `IMMEDIATE` the transaction asks for the lock from the start, and if it is taken, it waits. This option [has been in Django since version 5.1](https://docs.djangoproject.com/en/5.2/ref/databases/#sqlite-transaction-behavior).
- **`timeout: 20`**. How long a connection waits for the lock before giving up. A blog's writes take milliseconds, so twenty seconds is a very wide margin.

With WAL and `IMMEDIATE` together, readers never wait and writers queue instead of failing. In production I haven't seen a single "database is locked".

## Backups without stopping the site

Copying the file with `cp` while the application writes can give an inconsistent copy. SQLite has its own mechanism for this: the `.backup` command, which makes a consistent copy while the site keeps serving requests.

Every night a script:

1. Copies the database with `sqlite3 .backup` and compresses it. Compressed, it takes about 50 KB.
2. Packs the uploaded images, about 6 MB.
3. Keeps fourteen days on the server and uploads to Google Drive whatever isn't there yet, where it keeps thirty days.
4. Emails me if any step fails.

The off-site copy matters: if the machine disappears, the backups on its disk disappear with it. Recovering means creating a new machine following the repository's guide, downloading the latest backup, checking it with `PRAGMA integrity_check` and putting it in place. I have done it, and it is as simple as it sounds: with one file, restoring is copying a file.

## A copy before every migration

Nightly backups protect against losing the machine. But the most common risk in a deploy is a different one: a migration that goes wrong.

So before running `migrate`, the deploy script checks whether there are pending migrations. If there are, it copies the database, checks the copy with `PRAGMA quick_check` and only then migrates. If the copy fails, the deploy rolls back without touching anything. It keeps the last five copies of this kind, with the date and the commit in the name, so undoing a migration means restoring the file from before.

## What SQLite doesn't do

This setup has limits, and it is worth being clear about them:

- **Writes happen one at a time.** For a blog it doesn't matter. For an application with many users writing at once, it does.
- **It doesn't scale to several servers.** The file lives on one disk and only the processes on that machine can use it. If I needed two application servers behind a load balancer, SQLite would stop being an option.
- **The machine is a single point of failure.** For a personal site that is acceptable, because recovering takes little time and the backups live elsewhere.

I would move to PostgreSQL in two cases: if I needed more than one application server, or if lock waits started showing up in the logs. The change would be small, because the code only talks to the database through Django's ORM: change the settings and migrate the data.

## If you are weighing the same choice

If your Django application is mostly reads, lives on one server and has no bursts of concurrent writes, SQLite in production is a serious option, not a shortcut. What matters is not using it with the default settings: WAL, `IMMEDIATE`, a sensible timeout and backups with `.backup`.

The whole site is described in [This site](/en/cases/this-site/). If you have a [Django backend](/en/services/django-backend/) you want to simplify or take to production, [let's talk](/en/contact/).

## 4. Antes de publicar

1. Nestor revisa el español. Aprobado el 2 dic 2026.
2. Comprobado el 2 dic 2026: `transaction_mode` llegó en Django 5.1 (notas de la versión). Enlazadas la documentación de Django y la página de SQLite sobre WAL.
3. El cierre enlaza también el servicio de backend Django.
4. Nestor revisa el inglés. Aprobado el 2 dic 2026.
5. Publicar en los dos idiomas desde el admin y enlazar el post desde el caso "Este sitio" (`posts=` en `main/cases.py`). Hecho el 2 dic 2026.
