# nestorbracho.com

[![Check & deploy](https://github.com/NestorBracho/blogweb/actions/workflows/deploy.yml/badge.svg)](https://github.com/NestorBracho/blogweb/actions/workflows/deploy.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![Django 5.2](https://img.shields.io/badge/django-5.2-092E20?logo=django&logoColor=white)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

My professional site and bilingual (English/Spanish) blog, live at **[nestorbracho.com](https://nestorbracho.com)**:
who I am, the work I have done as case studies, my CV and a way to reach me.

It is also a small but complete example of how I build and run web applications: a Django backend with a
REST API, tests and linting in CI, and a hardened self-hosted deployment that costs nothing to run.

<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/images/home-light.jpg">
  <img src="docs/images/home.jpg" alt="Home page of nestorbracho.com: Nestor Bracho, Senior Full Stack Engineer · Python/Django, a short bio and buttons to the CV and the contact page">
</picture>

## Where to look

| To see...                              | Look at                                                                                              |
|----------------------------------------|------------------------------------------------------------------------------------------------------|
| Models, views, i18n                    | [`blog/`](blog), [`main/`](main), [`config/`](config)                                                 |
| A REST API with Django REST Framework  | [`blog/api/`](blog/api): list, detail and write serializers, staff-only writes                       |
| An LLM integration                     | [`blog/drafting.py`](blog/drafting.py): OpenAI Responses API, structured outputs parsed by Pydantic  |
| Tests                                  | `*/tests.py`: views, API permissions, feeds, forms, open-redirect protection                         |
| Browser tests                          | [`main/tests_clio.py`](main/tests_clio.py): the chat widget in Chromium (Playwright), API stubbed    |
| CI/CD                                  | [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml)                                       |
| Server configuration                   | [`deploy/`](deploy): nginx, a hardened systemd unit, backup and update scripts                       |
| Why it is built this way               | [`docs/adr/`](docs/adr): architecture decision records                                               |
| What is mine, the theme's or AI-assisted | [How this was built](#how-this-was-built)                                                          |

## Features

- Case studies of my work, each with its own page in both languages, kept in the repository and published only
  once complete ([ADR 8](docs/adr/0008-case-studies-in-the-repository.md)).
- Posts written in Markdown in both languages, with syntax highlighting, tables, admonitions and a copy button on
  code blocks. The rendered HTML is sanitized with nh3, so nothing in a post can run a script.
- Covers made at the size each part of the site shows them (WebP, and a JPEG for link previews) whenever a post's
  cover changes: the post page, cards and thumbnails each load only the pixels they need.
- Every page in English and Spanish at its own address (`/en/…`, `/es/…`), so both can be indexed and shared; the
  bare domain sends each visitor to their language, and English to crawlers and everyone else
  ([ADR 6](docs/adr/0006-language-in-the-url.md)). Interface strings are translated with gettext.
- Lists of posts rendered on the server. "Load more" is a link to the next page that htmx turns into an in-place
  update ([ADR 7](docs/adr/0007-server-rendered-lists-with-htmx.md)), and the live search reads the JSON API.
- An RSS feed per language, an XML sitemap that links each page to its other language, and `robots.txt`.
- In every page's `<head>`: a canonical URL without tracking parameters, `hreflang` links to the page in each
  language, Open Graph / Twitter Card metadata, and schema.org data (JSON-LD) for the person behind the site and
  for each post.
- A contact form that stores every request before emailing it, so a mail outage never loses a message.
- Newsletter sign-up with double opt-in: a signed, expiring link confirms each address, and the form never reveals
  who is already subscribed. A pending address gets the link again once an hour at most, so nobody can use the form
  to flood someone else's inbox.
- A honeypot field on both forms against spam bots, and a privacy policy in both languages.
- Rate limits per visitor on the API and both forms, telling visitors apart by the address Cloudflare reports
  ([`config/throttling.py`](config/throttling.py)).
- A Content-Security-Policy that only lets the site's own scripts run (none inline), on top of HSTS and Django's
  other security headers.
- Fonts and icons served by the site itself, cut down to the characters and icons it uses: pages make no requests
  to Google Fonts or a CDN.
- Light and dark themes, dark by default. The main site and the blog share a layout and stylesheet of their own
  ([ADR 9](docs/adr/0009-own-layout-for-the-main-site.md)).
- An optional command that drafts posts with OpenAI for me to review (see [AI-assisted drafts](#ai-assisted-drafts)).

## Architecture

```mermaid
flowchart LR
    visitor(["Visitor"]) -->|"HTTPS"| cloudflare["Cloudflare<br/>TLS, cache"]
    cloudflare -->|"HTTPS, origin certificate"| nginx
    subgraph vm ["Google Cloud e2-micro, Ubuntu 24.04"]
        nginx -->|"/media/"| media[("Uploaded images")]
        nginx -->|"Unix socket"| gunicorn["Gunicorn<br/>(systemd)"]
        gunicorn --> django["Django<br/>static files via WhiteNoise"]
        django --> sqlite[("SQLite, WAL mode")]
        backup[["Nightly backup"]] -.-> sqlite
        backup -.-> media
    end
    backup -.->|"rclone, 30 days"| drive[("Google Drive")]
```

- **Cloudflare** terminates TLS for visitors, caches static files and images, and reaches the origin over HTTPS
  with a Cloudflare origin certificate. The VM's firewall only accepts web traffic from Cloudflare's IP ranges.
- **nginx** serves uploaded images straight from disk and proxies everything else to Gunicorn over a Unix socket.
- **Django** serves its own static files with WhiteNoise (compressed, with cache-busting file names).
- **SQLite** in WAL mode holds all the data. A nightly job backs up the database and the images, keeps two weeks
  of them on the server and copies them to Google Drive with rclone, where it keeps 30 days.
- **Alerts** come by email: server errors and failed backups through the site's own SMTP provider, and downtime from
  a GitHub Actions workflow that checks the site every 30 minutes.

### CI/CD

```mermaid
flowchart LR
    push["Push or pull request"] --> check["Check<br/>ruff, Django checks, migrations,<br/>tests + coverage, collectstatic"]
    check -->|"main only"| deploy["Deploy over SSH<br/>(forced command)"]
    deploy --> update["deploy/update.sh<br/>check out the commit, install,<br/>copy the DB, migrate,<br/>collectstatic, reload"]
    update --> health["Health check"]
```

Every push and pull request runs the checks; the coverage report is published in each run's summary. Pushes to
`main` are then deployed by GitHub Actions with an SSH key that the server only allows to run
[`deploy/update.sh`](deploy/update.sh), and the job fails unless `/en/` answers `200` and the bare domain redirects
there afterwards. Each run deploys the commit it checked, never an older one than the site already runs, and copies
the database before running migrations. Gunicorn reloads gracefully, so a deploy doesn't drop requests.

## Design decisions

1. [SQLite in production](docs/adr/0001-sqlite-in-production.md)
2. [A single free-tier VM instead of a PaaS](docs/adr/0002-single-free-tier-vm.md)
3. [Cloudflare in front of the origin](docs/adr/0003-cloudflare-in-front-of-the-origin.md)
4. [Deploying from CI with a forced-command SSH key](docs/adr/0004-deploy-with-a-forced-command-ssh-key.md)
5. [Off-site backups to Google Drive](docs/adr/0005-off-site-backups-to-google-drive.md)
6. [The language in the URL](docs/adr/0006-language-in-the-url.md)
7. [Server-rendered lists of posts, with htmx for "Load more"](docs/adr/0007-server-rendered-lists-with-htmx.md)
8. [Case studies in the repository](docs/adr/0008-case-studies-in-the-repository.md)
9. [An own layout for the main site](docs/adr/0009-own-layout-for-the-main-site.md)

## Tech stack

- **Backend:** Python 3.12, Django 5.2, Django REST Framework, Markdown, Pygments and nh3
- **Frontend:** Django templates and plain CSS, with htmx and a few small scripts for the blog's search, "Load
  more" and image zoom
- **Infrastructure:** Google Cloud, Ubuntu 24.04, nginx, Gunicorn, systemd, Cloudflare, SQLite
- **Tooling:** GitHub Actions, ruff, coverage, pre-commit, pip-tools, pip-audit, Dependabot

## Project structure

```
config/        settings, root URLs, context processors and the modules the apps share
blog/          posts and categories: views, REST API, RSS feed, sitemaps, drafting command
main/          home, case studies, CV, about, contact and privacy pages, template tags
usermanager/   newsletter subscribers: sign-up and confirmation
templates/     the site's layout (site.html, the blog's too), the 500 page's (base.html) and shared partials
static/        theme assets, images and fonts
locale/        Spanish translations
deploy/        nginx, systemd, backup and update scripts, server guide (in Spanish)
docs/adr/      architecture decision records
brand/         brand kit: logo, favicons, share image and their generator
tools/         the script that makes the font files in static/fonts/
```

The apps' Python imports go in one direction only: `main` reads `blog`'s posts, and every app uses the shared
modules in `config/` (base model, forms, rate limits, sitemaps, structured data). Only `config`'s settings, root URLs
and context processors know about every app. Templates are the exception: `blog`'s templates and the shared layout
load `main`'s template tags (`{% load main_tags %}`), which include the canonical and alternate-language URLs from
`main/seo.py` that every page uses.

## Running locally

Requires Python 3.12.

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements-dev.txt
pre-commit install  # optional: run ruff before every commit
```

Create a `.env` file for development. Every other setting has a default that works locally;
[`.env.example`](.env.example) documents the production ones.

```dotenv
SECRET_KEY=dev-only-not-secret
DEBUG=True
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
# runserver speaks plain http; the server, only HTTPS
SECURE_SSL_REDIRECT=False
SESSION_COOKIE_SECURE=False
CSRF_COOKIE_SECURE=False
```

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Posts are written in the admin at `/admin/` (the path is configurable with `ADMIN_URL`).

## Checks

The same checks run in CI:

```bash
ruff check .
ruff format --check .
coverage run manage.py test && coverage report
```

Tests pass whatever `DEBUG` says. They run with the production settings, less what only the server provides: HTTPS
and the files `collectstatic` writes ([`config/test_runner.py`](config/test_runner.py)). CI also runs Django's
deployment checklist (`manage.py check --deploy`) on the production settings, which are the defaults.

The chat widget's tests drive a real browser and need Playwright's Chromium once (`playwright install chromium`);
without it they are skipped locally. In CI they must run: `REQUIRE_BROWSER_TESTS=1` turns a missing browser into a
failure. Playwright answers the widget's requests itself, so the tests never reach Clio.

## Dependencies

[`requirements.in`](requirements.in) lists what the site uses directly, and
[`requirements-dev.in`](requirements-dev.in) adds the development tools. [pip-tools](https://pip-tools.readthedocs.io/)
compiles them into the pinned `requirements.txt` (installed on the server) and `requirements-dev.txt` (installed in
CI and locally), with a note on why each package is there:

```bash
pip-compile --strip-extras requirements.in
pip-compile --strip-extras requirements-dev.in
pip-compile --strip-extras --upgrade-package django requirements.in  # update one package
```

CI fails if a `.in` file changed without recompiling and audits every pin with `pip-audit`. Dependabot proposes
updates every week and recompiles both files itself.

## AI-assisted drafts

```bash
python manage.py draft_article "Ownership in Rust" --category programming [--no-cover]
```

The command asks OpenAI's Responses API for an article in both languages as structured output (a Pydantic model the SDK
turns into a strict JSON schema and parses the answer into), saves it as an **unpublished draft** and, unless
`--no-cover` is passed, generates a cover image with the Image API. Nothing is published automatically: drafts are meant
to be reviewed and edited in the admin. It needs `OPENAI_API_KEY`; `OPENAI_MODEL` (default `gpt-6-astra`) writes the
article and `OPENAI_IMAGE_MODEL` (default `gpt-image-2.5-flare`) draws the cover. The tests give the command a real
client whose requests are answered in memory, so they never call the API.

## API

| Method                           | Endpoint                 | Description                                                         |
|----------------------------------|--------------------------|---------------------------------------------------------------------|
| `GET`                            | `/api/post/?page=N`      | Published posts, newest first, four per page                        |
| `GET`                            | `/api/post/?search=words`| Posts with every word somewhere in their title, description, body or category |
| `GET`                            | `/api/categories/`       | The four most recently active categories and their five latest posts |
| `POST`                           | `/api/post/`             | Staff only: create a post, a draft unless `is_published` is sent    |
| `GET`, `PUT`, `PATCH`, `DELETE`  | `/api/post/<id>/`        | Anyone can read a published post; staff can also read, edit, publish or delete drafts |

Post lists are paginated; `page_size` raises the page size up to 20. They only ever show published posts, also to
staff, because the site's search reads them. Responses are raw data for clients to format: dates in ISO 8601,
`read_time` in minutes and the cover's URL at each size (`cover_urls`); a post read by its `id` adds its Markdown
`body`. Writes return the post's `id` and its `slug`, made from the English title.
The API has no language in its URL. Pages send an `X-Language` header (`en` or `es`) with their own language;
without it, responses follow the language cookie or `Accept-Language`, and English otherwise. Links in the
responses point to the pages in that language.

Staff sign in through the admin and the API takes that session; there is no Basic or token authentication. Each
visitor, and each staff account, can make a limited number of requests a minute, and writes have a lower limit an
hour; past them the API answers `429` with a `Retry-After` header. The rates are in `REST_FRAMEWORK` in
[`config/settings.py`](config/settings.py).

## Deployment

Production runs on a single Google Cloud e2-micro VM behind Cloudflare. The step-by-step server guide, including
the CI/CD setup, is in [`deploy/README.md`](deploy/README.md) (in Spanish).

## Brand

The "~/bracho_" identity (wordmark, "nb_" monogram, favicons and the default share image) is described in
[`brand/BRAND.md`](brand/BRAND.md), next to the script that generates it. The site renders the wordmark as live
text ([`templates/lib/_brand_wordmark.html`](templates/lib/_brand_wordmark.html), styled in
[`static/css/brand.css`](static/css/brand.css)), so it follows the light and dark themes.

## How this was built

So that anyone reviewing this repository knows what to judge me on:

- **Design.** The site (home, cases, CV, contact, about, privacy and, since December 2026, the blog) has a design
  of its own, specified in [`docs/home-design.md`](docs/home-design.md) and built on
  [`static/css/site.css`](static/css/site.css) and [`static/css/blog.css`](static/css/blog.css). The blog's
  first visual design was the Coderon Jekyll theme (see [Credits](#credits)), which only the 500 page still uses. I
  ported its markup to Django templates. Its stylesheet and scripts are mostly as they came, with fixes where the
  site needed them: keyboard support for the header controls, the back to top button and the image zoom ([#32](https://github.com/NestorBracho/blogweb/pull/32),
  [#53](https://github.com/NestorBracho/blogweb/pull/53)), the icon fonts served from the site itself
  ([#50](https://github.com/NestorBracho/blogweb/pull/50)), and a script moved out of the page for the Content-Security-Policy.
  The styles I added live in their own files ([`static/css/brand.css`](static/css/brand.css) and
  `main/static/main/*/styles.css`).
- **June–July 2025: the project itself.** The apps and models, the bilingual content, the REST API, the contact and
  newsletter forms, and the first version of the article generator.
- **September–October 2026: AI-first.** After more than a year without changes, I did the rest in about three weeks
  with Claude Code as a pair programmer: the CI/CD pipeline and the deployment guide, the fixes from a code review,
  the tests, the architecture decision records and this README. Nearly all of those commits say so in a
  `Co-Authored-By: Claude` trailer. Since October 2026 every change goes through a pull request: I scope each
  change, check it locally and merge it once CI passes. The brand kit in [`brand/`](brand) was made with Claude
  Design.
- **What I decided.** The choices recorded in [`docs/adr/`](docs/adr) are mine; Claude co-wrote the code that
  carries them out and the records themselves. For example: SQLite in production
  ([ADR 1](docs/adr/0001-sqlite-in-production.md)), one free-tier VM ([ADR 2](docs/adr/0002-single-free-tier-vm.md)) behind Cloudflare
  ([ADR 3](docs/adr/0003-cloudflare-in-front-of-the-origin.md)), and `/en/` and `/es/` in every URL with English
  by default ([ADR 6](docs/adr/0006-language-in-the-url.md)).
- **Posts.** The two posts still published from June 2025 were drafted by the first version of the article
  generator. [`draft_article`](blog/management/commands/draft_article.py) now only saves drafts, for me to rewrite
  before publishing.

## Credits

The blog's first visual design, still used by the 500 page ([`static/css/main.css`](static/css/main.css) and
[`static/js/common.js`](static/js/common.js)), comes from the Coderon Jekyll theme by
[Artem Sheludko](https://jekyllthemes.io/developers/artem-sheludko), ported here to Django templates. Those files
are subject to the theme's own license.

The fonts in [`static/fonts/`](static/fonts) are [Poppins](https://github.com/itfoundry/Poppins) and
[Roboto Mono](https://github.com/googlefonts/RobotoMono), under the SIL Open Font License, and the icons of
[Font Awesome Free](https://fontawesome.com) 6.5.1 (font under the SIL Open Font License, icons under CC BY 4.0).
[`tools/subset_fonts.py`](tools/subset_fonts.py) cuts them down to what the site uses; each font's license is
next to it.

## License

The code is released under the [MIT License](LICENSE), except for the theme assets and the fonts listed
under [Credits](#credits).
