# FretFlow

A Django workspace for guitar practice and live performance.

Deployment Link: https://fretflow-din-jonvincent-g8.onrender.com/

The `develop` branch implements private songs, chart transposition, capo
suggestions, custom chord diagrams, auto-scroll, setlists, and Stage View.
The public Render URL currently runs the earlier `main` release. The final
`develop` to `main` merge and redeployment are pending the owner's approval.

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

For evaluation, `python manage.py seed_demo` creates `demo_member_g8` and
`demo_admin_g8` plus three sample songs and one setlist. It requires
`FRETFLOW_DEMO_MEMBER_PASSWORD` and `FRETFLOW_DEMO_ADMIN_PASSWORD` in the
environment, validates both passwords, and can be run again without duplicating
sample data. The demo Admin is staff but not a superuser and has no Django
model-edit permissions. The hosted migrations are applied; run this in the
Render shell after the new application code is deployed. Add only these test
accounts and their test passwords to this README before submission; no working
demo credentials exist on the current
`main` deployment yet.

In Git Bash, activate `.venv` and run `python manage.py createsuperuser`.
If an old database URL was exported in that shell, run `unset DATABASE_URL
SUPABASE_URL` first so Django reads the current `.env` values.

## Song library

Members can add a title, optional artist, original key, tempo, duration, and a
chord sheet or ASCII tab. In the visual editor, type or paste lyric lines, drag
a chord onto a word, or tap a chord and then a word. Existing chord chips can
be dragged or tapped to move them. Insert a six-string tab block and edit its
labeled rows without typing tab prefixes. The editor stores these actions in
the existing song-sheet format, so older songs remain editable and the chart
reader, transposition, and Stage View keep working. The song page displays
chords above lyrics; valid six-line ASCII tab staves stay aligned in a
horizontally scrollable block. Unknown chord markers and malformed tabs remain
visible with a warning. The original source is available on the song page.
The editor preserves spacing and accepts up to 50,000 characters. Search
matches titles and artists; the library pages through 20 songs at a time.
The dashboard shows the Member's real song total and five most recent edits.

The Browse songs page lists twelve database-backed starter presets. Staff can
create, edit, hide, or publish preset songs at `/songs/presets/`, including their
lyrics and chords. A Member imports an editable copy; later staff edits affect
future imports without overwriting an existing Member chart. The seeded presets
currently contain simplified chords and need lyrics entered by staff.

Every read, edit and delete is scoped to the signed-in Member. Another Member's
song URL returns 404; staff accounts cannot open the Member song workspace.
Deletion requires a confirmation page and a CSRF-protected POST.

Chart formatting uses the saved Song record in the private `fretflow` PostgreSQL
schema. Create, view, edit and delete all work through member pages; the chart
updates from the saved content on every view. Long tab lines scroll within the
chart instead of widening the page. A song cannot reuse the same title and
artist in one member's library.

## Chart and performance tools

The song page transposes recognized chords by -11 to +11 semitones and displays
capo shapes for frets 0 to 12. Notes use the member's sharp or flat preference.
Up to three capo frets are suggested by how many open chord shapes they produce.
The saved sheet stays unchanged. Click, hover, or focus a chord for its vector
diagram. Eight common open shapes are built in; members can save up to 50
private custom voicings. A missing shape reports "Diagram unavailable".

Members can start, pause, and resume auto-scroll on a chart even when the song
has no duration. The Speed slider adjusts scrolling from 0.5× to 2.0×; manual
scrolling pauses it. A song's tempo and duration remain editable metadata.

Setlists contain up to 50 owned songs. Members can add, remove, and reorder
songs; set a key, capo, and BPM for one setlist entry; and start a dark Stage
View with next/previous controls and auto-scroll. Only one Stage View is active
per member, and signing out ends it.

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

The earlier `main` deployment on December 6, 2026 returned HTTP 200 for the
public home and login pages, Django admin CSS, and site CSS; an invalid URL
returned the custom HTTP 404 page. The new release requires another deployment,
private-window login/core-feature checks, and test accounts
for Member and Admin before submission. Do not treat the older live site as
verification of the new `develop` features.

The pending `develop` migrations were applied to the hosted PostgreSQL database
on December 6, 2026 so local sessions using that database no longer fail on
missing columns. The current `main` application remains compatible and the
`develop` to `main` release is still on hold.

## Final SDD

The current release-candidate SDD is in
[`docs/FretFlow-Din-JonVincent-G8-SDD.pdf`](docs/FretFlow-Din-JonVincent-G8-SDD.pdf).
Its cover has the Deployment Link and GitHub Repository Link. It follows the
provided document template's sections and describes the implementation in `develop`.
Its release note must be updated after the final `main` deployment is verified.
