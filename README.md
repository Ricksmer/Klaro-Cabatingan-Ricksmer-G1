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
Authenticated users browse, search, and filter verified profiles of the President, Vice President, and Senators of the 20th Congress. Editors and Admins maintain profiles, multiple terms of office, and political parties.

| Role | Access |
|---|---|
| Anonymous Visitor | Redirected to Login on all core views |
| Citizen | Browse directory, search by name/party, filter by office level, view full profile & term history (read-only) |
| Editor | Citizen access + create profiles, manage political parties, and edit/delete **only profiles they created** (accessing another Editor's record returns `403`) |
| Admin | Full Editor access across **all** politician profiles + user/role management in Django Admin |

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

### 5. Apply migrations and load official profiles

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py load_politicians
```

### 6. Run the development server

```bash
python manage.py runserver
```

Open http://127.0.0.1:8000/.

## Running Automated Tests

Klaro includes 21 automated Django test cases (`16` core feature tests in `politicians/tests.py` and `5` standard account feature tests in `accounts/tests.py`) covering valid/invalid inputs, constitutional & term business rules, login enforcement, role isolation, creator-ownership (`403`) protection, custom `404` handling, and seed integrity.

Run the entire test suite with:

```bash
python manage.py test
```

For verbose per-test output (recommended for screenshots/verification):

```bash
python manage.py test -v 2
```

To run only the core feature tests:

```bash
python manage.py test politicians -v 2
```

## Project Structure

```
Klaro-Cabatingan-Ricksmer-G1/
├── accounts/          # Custom User model, auth/profile forms, views, role decorator, tests
├── politicians/       # Politician/Party/Position/TermOfOffice models, formset, views, seed command, tests
├── config/            # Django settings, root URLs, custom error views
├── templates/         # Shared layout, custom 400/403/404/500 pages, account & politician templates
├── docs/              # Increment reports (PD2, PD3)
├── manage.py
├── requirements.txt
└── .env.example
```
