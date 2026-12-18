# Nagarik Voice

**Your Community. Your Voice. Our Responsibility.**

Nagarik Voice is a civic issue reporting platform. Citizens report public infrastructure problems (potholes, broken streetlights, blocked drains and more) with photos and locations. Municipal administrators and department staff review, assign, track and resolve the reports, with progress updates and completion evidence.

> **Status:** in development. See [docs/PROGRESS.md](docs/PROGRESS.md) for progress and [docs/ROADMAP.md](docs/ROADMAP.md) for the full plan.
>
> This is an independent project. It demonstrates the government workflow with administrator and staff accounts; real government offices do not receive reports automatically.

## Screenshots

**Home page**
![Home page](docs/screenshots/home.png)

**Issue Map: problems shown on the map of Nepal**
![Issue Map](docs/screenshots/issue-map.png)

| Report a problem (citizen) | My complaints (citizen) |
|---|---|
| ![Report form](docs/screenshots/report-form.png) | ![My complaints](docs/screenshots/my-complaints.png) |

| Complaint details with before and after photos | My work (department staff) |
|---|---|
| ![Complaint details](docs/screenshots/complaint-detail.png) | ![Staff work list](docs/screenshots/staff-work.png) |

| Admin overview | Analytics (admin) |
|---|---|
| ![Admin overview](docs/screenshots/admin-overview.png) | ![Analytics](docs/screenshots/analytics.png) |

## Tech stack

Python 3.14 · Django 6.0 · Tailwind CSS v4 · JavaScript · SQLite (development) / PostgreSQL (production) · Leaflet + OpenStreetMap · Chart.js

## Run it locally (Windows, PowerShell)

Requirements: Python 3.12+ and Node.js 20+.

```powershell
# 1. Create and activate a virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Install Python packages
pip install -r requirements.txt

# 3. Create your private settings file, then put a new secret key in it
Copy-Item .env.example .env
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"

# 4. Install Tailwind and build the CSS (inside the frontend folder)
cd frontend
npm install
npm run build:css
cd ..

# 5. Create the database tables and your first administrator account
python manage.py migrate
python manage.py createsuperuser

# 6. Start the development server
python manage.py runserver
```

Open http://127.0.0.1:8000/ in your browser.

While editing templates, run `npm run watch:css` inside `frontend` in a second terminal so the CSS rebuilds automatically.

> If PowerShell blocks `Activate.ps1`, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

## Demo accounts (local only)

```powershell
python manage.py seed_demo
```

This creates three accounts, all with the password `Demo@12345`:

| Role | Email |
|---|---|
| Administrator | `admin@demo.np` |
| Roads department staff | `roads.staff@demo.np` |
| Citizen | `citizen@demo.np` |

It also creates four departments. The command refuses to run when `DJANGO_DEBUG=False`.

## English and Nepali

Visitors switch language with the **EN / नेपाली** buttons in the header. The Nepali texts live in
`backend/locale/ne/LC_MESSAGES/django.po`.

After adding or changing text in a template or in Python code:

```powershell
python manage.py translations           # adds new texts to django.po and compiles django.mo
# translate the new empty msgstr "" lines in django.po, then run it again
python manage.py translations --check   # only reports missing translations
```

This command replaces Django's `makemessages`/`compilemessages`, which need GNU gettext. Commit both `django.po` and `django.mo`.

On the complaint and feedback forms, the **नेपालीमा लेख्नुहोस्** switch turns Roman typing into Nepali. For example, `saDakamaa khaalDo` becomes `सडकमा खाल्डो`.

## Maps

All maps use [Leaflet](https://leafletjs.com/) with free [OpenStreetMap](https://www.openstreetmap.org/) tiles, so no API key or payment is needed. Leaflet is stored in `frontend/static/vendor/leaflet/`.

The **Issue Map** page opens with all of Nepal in view. Below the map is a list of places with reported problems: click one to zoom to it, or press **Show all of Nepal** to zoom back out.

## Run the tests

```powershell
python manage.py test
```

## Deploy to production

The same code runs in production; only the environment variables change.

1. **Environment variables** (see the production block in `.env.example`):
   - `DJANGO_SECRET_KEY`: a new, long random key
   - `DJANGO_DEBUG=False`
   - `DJANGO_ALLOWED_HOSTS`: your domain
   - `DJANGO_CSRF_TRUSTED_ORIGINS`: `https://` plus your domain
   - `DATABASE_URL`: your PostgreSQL connection string
   - `EMAIL_*` and `SITE_URL`: for real email notifications
   - `DJANGO_SERVE_MEDIA=True`: lets Django serve uploaded photos. This needs a persistent disk for `media/`. Set it to False if nginx or cloud storage serves `/media/` instead.
2. **Build and start commands:**
   ```bash
   pip install -r requirements.txt
   (cd frontend && npm ci && npm run build:css)
   python manage.py collectstatic --noinput
   python manage.py migrate
   gunicorn --pythonpath backend nagarik_voice.wsgi --bind 0.0.0.0:$PORT
   ```
3. **Check:** `python manage.py check --deploy` should report no issues. HTTPS is required: cookies are secure-only and HTTP redirects to HTTPS.

What production uses:
- [WhiteNoise](https://whitenoise.readthedocs.io/) serves CSS and JavaScript, compressed and with long-term caching.
- PostgreSQL through `DATABASE_URL`. Without that variable, SQLite is used.
- Gunicorn as the web server (Linux hosts).

## Project structure

The code is split into a **backend** (Django: data, rules, security) and a **frontend** (what the browser shows).
`manage.py` stays in the main folder and finds the backend code by itself, so every `python manage.py ...` command is run from the main folder.

```
nagarik-voice/
├── manage.py              # run all Django commands from here
├── backend/
│   ├── nagarik_voice/     # project settings and main URL routes
│   ├── core/              # public pages (home, about, how it works, contact)
│   ├── accounts/          # custom user, roles, login/registration, profiles
│   ├── departments/       # municipalities, departments, staff
│   ├── complaints/        # complaints, photos, locations, maps, status history, feedback
│   ├── notifications/     # in-app notifications
│   ├── dashboards/        # citizen, administrator and staff dashboards
│   └── locale/            # Nepali translations
├── frontend/
│   ├── templates/         # every HTML page: base.html, partials/, and one folder per app
│   ├── static/            # CSS source (src/), built CSS (css/), JavaScript, images, vendor libraries
│   └── package.json       # Tailwind build scripts
├── media/                 # uploaded photos (created automatically, not in Git)
├── docs/                  # roadmap and progress tracker
├── requirements.txt       # Python packages
└── .env                   # private settings (not in Git)
```

