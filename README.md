# FretFlow

A Django workspace for guitar practice and live performance.

Deployment Link: https://fretflow-din-jonvincent-g8.onrender.com/

Accounts and a private song library are available. Saved bracketed chords and
ASCII tabs render as readable charts. Transposition, diagrams and setlists are
planned for later steps.

## Run on Windows

Use Python 3.12 or newer and Node.js 22 or newer (for the Supabase CLI).

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Skip copying the template when `.env` already contains your credentials.
If you run `py manage.py runserver` without activating `.venv`, install the
requirements for that Python interpreter too: `py -m pip install -r requirements.txt`.
An error such as `No module named 'dj_database_url'` means that interpreter
is missing the project dependencies.
Set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DATABASE_URL` and `SUPABASE_URL` in
`.env`. Keep `DJANGO_DEBUG=False` except during local development; set it to
`True` when you need Django's development diagnostics.
Generate a signing key with:

```powershell
.\.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Use the PostgreSQL **Session pooler** URI from Supabase's Connect panel, with
`?sslmode=require`. URL-encode special characters in its password. A Supabase
API key cannot replace this PostgreSQL connection. The linked Supabase project
is **Fretora**; its managed database keeps the name `postgres`.

```powershell
.\.venv\Scripts\python.exe scripts\setup_supabase.py
.\.venv\Scripts\python.exe manage.py collectstatic --noinput
.\.venv\Scripts\python.exe manage.py runserver
```

Open <http://127.0.0.1:8000/>. The setup script invokes Supabase CLI v3 to
create the private `fretflow` schema, then runs Django migrations. Django owns
application-table migrations; do not add the private schema to the Data API's
exposed schemas. The app runtime uses PostgreSQL; the isolated test runner uses
an in-memory SQLite database and never connects to hosted application data.
WhiteNoise serves the collected CSS, JavaScript, fonts and images when
`DJANGO_DEBUG=False`, including Django's `/admin/` pages. Run `collectstatic`
again after changing static files.

## Accounts

Public registration creates a Member and signs them in. Members can edit only
their own profile and preferences. Django staff accounts use a separate Admin
dashboard; entering another role's dashboard URL returns 403. Logout uses a
CSRF-protected POST.

The Admin dashboard's **View Accounts** link opens an in-app account list with
username and email search. Each result has its own account detail page. These
pages require staff access; they do not open Django's administration site.

Create the site's administrator privately:

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

No default administrator or shared password is included.

In Git Bash, activate `.venv` and run `python manage.py createsuperuser`.
If an old database URL was exported in that shell, run `unset DATABASE_URL
SUPABASE_URL` first so Django reads the current `.env` values.

## Song library

Members can add a title, optional artist, and a chord sheet or ASCII tab.
Place a chord marker such as `[Am]` before the lyric it belongs to. The song
page displays that chord above the lyric; consecutive ASCII tab lines keep
their alignment in one horizontally scrollable staff. Unknown markers remain
visible as text. The original source is available on the same page.
The editor preserves spacing and accepts up to 50,000 characters. Search
matches titles and artists; the library pages through 20 songs at a time.
The dashboard shows the Member's real song total and five most recent edits.

Every read, edit and delete is scoped to the signed-in Member. Another Member's
song URL returns 404; staff accounts cannot open the Member song workspace.
Deletion requires a confirmation page and a CSRF-protected POST.

Chart formatting uses the saved Song record in the private `fretflow` PostgreSQL
schema. Create, view, edit and delete all work through member pages; the chart
updates from the saved content on every view. Long tab lines scroll within the
chart instead of widening the page. Transposition, diagrams, auto-scrolling
and setlists belong to later steps.

## Checks

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

```powershell
.\.venv\Scripts\python.exe manage.py test
```

The test command uses its isolated in-memory database and does not load `.env`.

The templates use a locally hosted Instrument Sans font. Its license is in
`static/accounts/fonts/OFL.txt`.

Shared brand assets live in `static/assets/`. The supplied guitar-pick logo is
used by the shared header and browser icon. `static/root.css` contains the
supplied brand palette and loads before the component styles on every page.
The shared UI now uses its dark background, orange actions, typography and
control tokens directly. Account and dashboard layouts adapt to phone widths.

The Project Development 2 completion report is in `docs/`. Working planning,
design and verification notes remain local and excluded from version control.

`DEBUG` is controlled by `DJANGO_DEBUG` in `.env` and defaults to `False`.

## Render deployment

The public service is at the Deployment Link above. Render deploys the `main`
branch as a Python Web Service with the repository root as its working directory.
Use these commands in the Render service settings:

```text
Build: pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate --noinput
Start: gunicorn fretflow.wsgi:application --bind 0.0.0.0:$PORT
```

Set `DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY`, and the Supabase PostgreSQL
Session pooler `DATABASE_URL` privately in Render. Its automatically supplied
`RENDER_EXTERNAL_HOSTNAME` is included in Django's allowed hosts and trusted
HTTPS origins. The database URL must use SSL and point to the existing private
`fretflow` schema configured in Django.

After the `develop` to `main` deployment on December 6, 2026, the public home
and login pages, Django admin CSS, and site CSS returned HTTP 200; an invalid
URL returned the custom HTTP 404 page. Private-window account and song workflow
checks and evaluator test-account details still need to be recorded.
