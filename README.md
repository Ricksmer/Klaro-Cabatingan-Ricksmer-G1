# Klaro

Klaro is a web-based political information and civic literacy system for Filipino citizens, storing verified records on the President, Vice President, and Senators of the Philippines alongside source-cited news, a plain-language civic dictionary, and neutral side-by-side claim comparisons.

- **Course:** CSIT327 Information Management 2
- **Section:** G1
- **Author:** Ricksmer Cabatingan
- **Live Deployment:** https://klaro-u2ud.onrender.com
- **GitHub Repository:** https://github.com/Ricksmer/Klaro-Cabatingan-Ricksmer-G1

> **Note on free hosting:** Render's free tier sleeps after inactivity. If the site has been idle, the first page load may take 30–60 seconds while the container wakes up.

## Test Accounts

Use these test accounts to evaluate every role on the deployed site (test passwords only):

| Role | Email | Password | What to test |
|---|---|---|---|
| **Admin** | `admin123@gmail.com` | `user123456` | Full CRUD across all profiles & civic records, Admin Summary Reports (`/dashboard/admin/`), Approve/Reject corrections (`/civic/corrections/`), Django Admin (`/admin/`) |
| **Editor (Owner)** | `editor123@gmail.com` | `user123456` | Manage own politician profiles (`/politicians/manage/`), multi-term editing, parties, sources, news entries, dictionary terms, claims, submit corrections |
| **Editor (Second Editor)** | `editor2@gmail.com` | `user123456` | Ownership / anti-IDOR check: opening `/politicians/manage/1/edit/` (owned by `editor123`) returns custom `403 Access denied` |
| **Citizen** | `citizen123@gmail.com` | `user123456` | Browse/search/filter `PUBLISHED` politicians, news, dictionary, and claim comparisons; save/remove bookmarks (`/civic/bookmarks/`); blocked from Editor/Admin routes |

## Tech Stack

- **Backend & Frontend:** Full-stack Django 6.1 (Django templates, Plus Jakarta Sans & Inter typography, left sidebar navigation, Light/Dark theme toggle, custom SVG brand logos, Lucide icons)
- **Production Server & Static Files:** Gunicorn (`gunicorn`) + WhiteNoise (`whitenoise`) serving compressed static assets and 26 official politician portraits over HTTPS on Render
- **Database:** PostgreSQL hosted on Supabase (`sslmode=require`), with automatic in-memory SQLite support for automated tests
- **Authentication & Security:** Django built-in auth (PBKDF2 hashed passwords, CSRF, `HttpOnly` / `SameSite=Lax` / `Secure` cookies on HTTPS, view-level role & ownership enforcement)
- **Media:** Pillow (custom profile/politician photo uploads with bundled official portraits and initials-avatar fallback)

## Implemented Features (100% of SDD F-01 to F-10)

### Standard Features (`F-01` — Project Development 1)
1. **Account Registration**: Server-side validated registration with email format & case-insensitive uniqueness checks, contact number validation, and password confirmation. Self-registration always assigns the `Citizen` role.
2. **Login / Logout**: Email + password authentication, safe `next` redirect validation, and POST-only logout.
3. **Role-Based Dashboards**: Dedicated dashboards for `Admin`, `Editor`, and `Citizen` protected by `@role_required`.
4. **User Profile**: Authenticated users view and edit only their own profile (`/profile/` and `/profile/edit/`).

### Core & Civic Literacy Features (`F-02` to `F-10` — PD2, PD3 & Final Increment)
- **Politician Profiles (`F-02`)**: Verified profiles of the President, Vice President, and Senators of the 20th Congress with party affiliation (nullable for independents), multiple terms of office, biography, birth date, photo, content status (`DRAFT`/`PUBLISHED`/`FLAGGED`), profile view counter, and linked sources.
- **Source-Cited News Entries (`F-03`)**: Editor/Admin CRUD for governance news summaries linked to reusable verified sources (`BR-11`: ≥1 source required before publishing; `BR-18`: Citizens see `PUBLISHED` only).
- **Civic Dictionary (`F-04`)**: Plain-language glossary of Philippine constitutional and legislative terms with case-insensitive uniqueness (`BR-19`), view-count tracking (`BR-26`), and a 50-term initial seed (`load_civic_data`).
- **Shared Source Linking (`F-05`)**: Reusable reference URLs (`UNIQUE(url)`, `BR-10`) linked across politicians, news entries, and claims with `ON DELETE PROTECT` integrity (`BR-13`).
- **Search & Filtering (`F-06`)**: Search and filter politician profiles by name, party, and office level; keyword search across news entries; keyword and A–Z letter filtering across the civic dictionary; keyword and politician filtering on claims.
- **Claim Comparison (`F-07`)**: Side-by-side comparison placing a politician's public claim beside `SUPPORTS` and `CONFLICTS` sources (`BR-12`, `BR-14`, `BR-15`) without issuing a true/false verdict (`BR-16`).
- **Content Status & Corrections Workflow (`F-08`)**: `DRAFT`/`PUBLISHED`/`FLAGGED` lifecycle across records plus Editor-submitted (`PENDING`) and Admin-reviewed (`APPROVED`/`REJECTED`) corrections with single-target and reviewer/timestamp database constraints (`BR-22`–`BR-25`).
- **Citizen Bookmarks (`F-09`)**: Registered users save and remove politicians, news entries, and dictionary terms with single-target and per-user uniqueness constraints (`BR-20`, `BR-21`).
- **Admin Dashboard Summary Reports (`F-10`)**: Live counts of users by role, records per category (politicians, news, dictionary terms, claims, sources, parties), officials per position and party, most-viewed profiles and dictionary terms, and pending corrections count.

### Role Access Matrix

| Role | Access |
|---|---|
| Anonymous Visitor | Redirected to Login on all protected views |
| Citizen | Browse, search, and filter `PUBLISHED` politician profiles, news entries, civic dictionary terms, and claim comparisons; manage own bookmarks (`/civic/bookmarks/`); edit own account profile |
| Editor | Citizen access + create/manage shared sources, parties, politician profiles, news entries, dictionary terms, and claims (edit/delete **only records they created**; `403` on others); submit corrections (`/civic/corrections/submit/`) |
| Admin | Full Editor access across **all** records + review (`Approve` / `Reject`) pending editor corrections + live summary reports dashboard (`/dashboard/admin/`) + user/role management in Django Admin |

### Security, Validation & Data Integrity Highlights
- **Validation & Business Rules**: Constitutional minimum age checks (40 for President/Vice President, 35 for Senator), 6-year maximum term length, non-overlapping terms per politician, single-holder executive office conflict checks, image MIME/extension + 2 MB upload cap, and custom `400`, `403`, `404`, and `500` error pages.
- **Security & Access Control**: `@login_required` and `@role_required` enforced in every view, HTTP method decorators (`@require_GET`, `@require_POST`, `@require_http_methods`), creator-ownership (`403`) anti-IDOR checks, CSRF protection on every POST form, zero raw SQL or `|safe`, and `.env`-driven `SECRET_KEY` / `DEBUG` / `ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS` / `SECURE_COOKIES`.
- **Data Integrity**: Database `UniqueConstraint` and `CheckConstraint` rules across all models, purposeful `on_delete` behaviors (`CASCADE`, `PROTECT`, `SET_NULL`), `transaction.atomic()` around multi-step saves/deletes, `select_related` / `prefetch_related` query optimization, and POST-only confirmation pages before deletion.

## Deployment Steps Followed (Render + Supabase)

1. **Hosted Database (Supabase PostgreSQL):** Provisioned a PostgreSQL database on Supabase (`sslmode=require`), applied all migrations (`python manage.py migrate`), seeded the 26 verified national officials (`python manage.py load_politicians`) and 50 civic dictionary terms / sources / news / claims (`python manage.py load_civic_data`), and created one test account per role.
2. **Production Configuration (`deploy/production-settings`):**
   - Added `gunicorn` and `whitenoise` to `requirements.txt`.
   - Configured `WhiteNoiseMiddleware`, `STATIC_ROOT`, and `CompressedStaticFilesStorage` in `config/settings.py`.
   - Configured `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` (auto-detecting `RENDER_EXTERNAL_HOSTNAME`), `SECURE_PROXY_SSL_HEADER`, and automatic `SESSION_COOKIE_SECURE` / `CSRF_COOKIE_SECURE` over HTTPS on Render.
   - Added `build.sh` (`pip install -r requirements.txt`, `collectstatic --noinput`, `migrate --noinput`) and `render.yaml`.
3. **Render Web Service Setup:**
   - Created a free Render Web Service connected to `https://github.com/Ricksmer/Klaro-Cabatingan-Ricksmer-G1` on branch `main`.
   - Set **Build Command** to `bash build.sh` and **Start Command** to `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`.
   - Set environment variables in the Render dashboard: `PYTHON_VERSION=3.13.2`, `DEBUG=False`, `SECRET_KEY`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT=5432`.
4. **Verification:** Deployed publicly over HTTPS at https://klaro-u2ud.onrender.com and verified login across roles, static assets (including Django Admin), core/civic CRUD, `403` ownership blocking, and custom `404` page on invalid URLs (`/politicians/99999/`).

## Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/Ricksmer/Klaro-Cabatingan-Ricksmer-G1.git
cd Klaro-Cabatingan-Ricksmer-G1
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv

# Windows (PowerShell)
venv\Scripts\Activate.ps1
# Windows (cmd)
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env` (in the same directory as `manage.py`) and fill in your Supabase PostgreSQL values:

```env
SECRET_KEY=
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=https://klaro-u2ud.onrender.com
DB_NAME=postgres
DB_USER=
DB_PASSWORD=
DB_HOST=
DB_PORT=5432
```

Generate a `SECRET_KEY` with:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

`.env` is listed in `.gitignore` and must never be committed.

### 5. Apply migrations and load official profiles & civic data

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py load_politicians
python manage.py load_civic_data
```

### 6. Run the development server

```bash
python manage.py runserver
```

Open http://127.0.0.1:8000/.

## Running Automated Tests

Klaro includes **31 automated Django test cases** (`16` core politician tests in `politicians/tests.py`, `10` civic module, bookmark, correction & summary report tests in `civic/tests.py`, and `5` standard account tests in `accounts/tests.py`).

```bash
python manage.py test -v 2
```

## Project Structure

```text
Klaro-Cabatingan-Ricksmer-G1/
├── accounts/          # Custom User model, auth/profile forms, views, role dashboards & Admin reports, tests
├── politicians/       # Politician, Party, Position, TermOfOffice models, formset, views, seed command, tests
├── civic/             # Source, Article, DictionaryTerm, Claim/ClaimSource, Bookmark, Correction models, views, seed, tests
├── config/            # Django settings (WhiteNoise/HTTPS), root URLs, custom 400/403/404/500 error views
├── templates/         # Shared sidebar layout, error pages, account, dashboard, politician & civic templates
├── static/img/        # Klaro SVG brand logos (mark, main, sub) and 26 official politician portraits
├── docs/              # Final SDD PDF/DOCX (Klaro-Cabatingan-Ricksmer-G1-SDD.pdf), PD2, PD3, and Progress Reports
├── build.sh           # Render build script (install, collectstatic, migrate)
├── render.yaml        # Render deployment blueprint
├── manage.py
├── requirements.txt
└── .env.example
```
