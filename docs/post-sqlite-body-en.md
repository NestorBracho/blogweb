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
