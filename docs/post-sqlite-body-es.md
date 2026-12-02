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
