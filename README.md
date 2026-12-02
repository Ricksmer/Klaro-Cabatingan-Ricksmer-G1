# Klaro

Klaro is a web-based political information and civic literacy system for Filipino citizens, storing verified records on the President, Vice President, and Senators of the Philippines.

- **Course:** CSIT327 Information Management 2
- **Section:** G1
- **Author:** Ricksmer Cabatingan

## Tech Stack

- Full-stack Django 6.1 (backend and frontend through Django templates)
- PostgreSQL hosted on Supabase (with in-memory SQLite test runner support)
- Django built-in authentication (hashed passwords, CSRF & session hardening)
- Pillow (profile and politician photo uploads)

## Features

### Standard Features (Project Development 1)
1. **Account Registration**: Registration form with server-side validation, email format & case-insensitive uniqueness checks, contact number validation, and password confirmation. Self-registration always creates a `Citizen`.
2. **Login / Logout**: Email + password authentication, safe `next` redirect validation, and POST-only logout.
3. **Role-Based Dashboards**: Separate dashboards for `Admin`, `Editor`, and `Citizen` with view-level `@role_required` access checks.
4. **User Profile**: Authenticated users view and edit only their own profile (`/profile/` and `/profile/edit/`).

### Core Feature: Politician Profiles (Project Development 2 & 3 – Hardened)
Authenticated users browse, search, and filter verified profiles of the President, Vice President, and Senators of the 20th Congress. Editors and Admins maintain profiles, multiple terms of office, political parties, content status (`DRAFT`/`PUBLISHED`/`FLAGGED`), and verified source links.

| Role | Access |
|---|---|
| Anonymous Visitor | Redirected to Login on all core views |
| Citizen | Browse published directory/news/dictionary/claims, search & filter, view full profile & term history (read-only) |
| Editor | Citizen access + create/manage sources, politicians, news entries, dictionary terms, and claim comparisons; edit/delete **only records they created** (`403` on others' records) |
| Admin | Full Editor access across **all** records + summary reports dashboard + user/role management in Django Admin |

### Final Increment Modules (100% of SDD F-01 to F-10 Implemented)
- **Shared Sources (`F-05`)**: Reusable verified URLs (`UNIQUE(url)`) linked to politicians, news entries, and claims with `ON DELETE PROTECT` integrity (BR-13) and publish enforcement requiring ≥1 source (BR-11).
- **Source-Cited News Entries (`F-03`, `F-06`)**: Editor/Admin CRUD, `DRAFT`/`PUBLISHED`/`FLAGGED` visibility rules (BR-18), and keyword search for citizens.
- **Civic Dictionary (`F-04`, `F-06`)**: Plain-language glossary of Philippine civic and legislative terms with case-insensitive uniqueness (BR-19), alphabetical + keyword search, view-count tracking (BR-26), and a 50-term initial seed (`load_civic_data`).
- **Claim Comparison (`F-07`)**: Side-by-side comparison placing a politician's public claim next to `SUPPORTS` and `CONFLICTS` sources without issuing a true/false verdict (BR-15, BR-16).
- **Content Status & Corrections Workflow (`F-08`)**: `DRAFT`/`PUBLISHED`/`FLAGGED` lifecycle across content records plus Editor-submitted (`PENDING`) and Admin-reviewed (`APPROVED`/`REJECTED`) corrections enforcing BR-22 through BR-25.
- **Citizen Bookmarks (`F-09`)**: Registered users save/remove politicians, news entries, and dictionary terms with single-target and per-user uniqueness constraints (BR-20, BR-21).
- **Admin Summary Reports (`F-10`)**: Record counts per category, officials per position and party, top most-viewed politician profiles and dictionary terms, and pending correction queue count on the Admin dashboard.

### Hardening Highlights (Project Development 3)
- **Validation & Business Rules**: Constitutional minimum age checks (40 for President/Vice President, 35 for Senator), 6-year maximum term length, non-overlapping terms per politician, single-holder executive office conflict checks, image MIME/extension + 2 MB size checks, and custom `400`, `403`, `404`, and `500` error pages.
- **Security & Access Control**: `@login_required` and `@role_required` enforced in views, HTTP method decorators (`@require_GET`, `@require_POST`, `@require_http_methods`), creator-ownership (`403`) anti-IDOR checks, CSRF protection on every POST form, zero raw SQL or `|safe`, and `.env`-driven `SECRET_KEY` / `DEBUG` / `ALLOWED_HOSTS`.
- **Data Integrity**: Database `UniqueConstraint` and `CheckConstraint` rules, purposeful `on_delete` behaviors (`CASCADE`, `PROTECT`, `SET_NULL`), `transaction.atomic()` around multi-step saves/deletes, `select_related` / `prefetch_related` query optimization, and POST-only confirmation pages before deletion.

## Setup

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

Klaro includes 31 automated Django test cases (`16` core feature tests in `politicians/tests.py`, `10` civic module, bookmark, correction & summary report tests in `civic/tests.py`, and `5` standard account feature tests in `accounts/tests.py`) covering valid/invalid inputs, constitutional & term business rules, source-linking, claim-comparison, bookmark & correction workflow constraints, login enforcement, role isolation, creator-ownership (`403`) protection, custom `404` handling, admin summary reports, and seed integrity.

Run the entire test suite with:

```bash
python manage.py test
```

For verbose per-test output (recommended for screenshots/verification):

```bash
python manage.py test -v 2
```

To run only the civic module tests:

```bash
python manage.py test civic -v 2
```

## Project Structure

```
Klaro-Cabatingan-Ricksmer-G1/
├── accounts/          # Custom User model, auth/profile forms, views, role decorator, tests
├── politicians/       # Politician/Party/Position/TermOfOffice models, formset, views, seed command, tests
├── civic/             # Source, Article, DictionaryTerm, Claim/ClaimSource models, views, seed command, tests
├── config/            # Django settings, root URLs, custom error views
├── templates/         # Shared layout, custom 400/403/404/500 pages, account, politician & civic templates
├── docs/              # SDD and increment progress reports (PD2, PD3, Final Increment)
├── manage.py
├── requirements.txt
└── .env.example
```
