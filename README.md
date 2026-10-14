# RehabConnect: Tele-Rehabilitation System

A web platform where physiotherapists assign exercise plans and patients follow them from home, log their progress and book online sessions.





## Getting started

You need **Python 3.10 or newer** and **Git**.

```bash
# 1. Clone the repository
git https://github.com/Aayush260107/mini_project-.git
cd <mini_project>

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create the database tables
python manage.py migrate

# 5. (Optional) create an admin account for /admin/
python manage.py createsuperuser

# 6. Run the development server
python manage.py runserver
```

Open http://127.0.0.1:8000/ in your browser.

Tailwind is loaded from its CDN in `templates/base.html`, so you need an internet connection while developing and no extra install.

## Pages

| URL | What it is |
|---|---|
| `/` | Homepage |
| `/accounts/register/` | Sign up (choose patient or therapist) |
| `/accounts/login/` | Log in |
| `/accounts/dashboard/` | Redirects to the right dashboard for your role |
| `/accounts/dashboard/patient/` | Patient dashboard (patients only) |
| `/accounts/dashboard/therapist/` | Therapist dashboard (therapists only) |
| `/admin/` | Django admin (superuser only) |

## Project structure

```
config/        project settings and main urls
accounts/      custom User (with role), patient/therapist profiles, login, register
core/          public pages (homepage)
templates/     base.html, partials/ (navbar, footer, messages), pages
static/        static files (CSS, images)
```

All pages extend `templates/base.html`, so the navbar and footer are written once in `templates/partials/`.


## Running the tests

```bash
python manage.py test
```

