# RehabConnect: Tele-Rehabilitation System

A web platform where physiotherapists assign exercise plans and patients follow them from home, log their progress and book online sessions.
Built as our first-year college project (CSE, VTU).

> Prototype for learning purposes. This is not a medical device.

## Features

| Feature | Status |
|---|---|
| Homepage (hero, features, how it works) | Done |
| Sign up / log in / log out with roles (patient or therapist) | Done |
| Role-based dashboards (today's plan, adherence, appointments / patient progress, requests) | Done |
| Exercise library (search, filters, add / edit / delete by therapists) | Done |
| Assigned exercise plans (sets, reps, days per week) | Done |
| Progress tracking (completion and pain level) with adherence index | Done |
| Appointments with a video-call link (request, confirm, complete, cancel) | Done |
| Colour palette and font | Done |

## Tech stack

- **Frontend:** HTML (Django templates) + Tailwind CSS
- **Backend:** Django 5.2 (Python)
- **Database:** SQL (SQLite during development)
- **Tools:** Git, GitHub, VS Code

## Getting started

You need **Python 3.10 or newer** and **Git**.

```bash
# 1. Clone the repository
git clone https://github.com/<username>/<repo-name>.git
cd <repo-name>

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create the database tables
python manage.py migrate

# 5. (Optional) load demo data: therapist, 2 patients, exercises, plans, logs
python manage.py seed_demo
#    demo logins: dr_meera, ravi, anita (password: Rehab@12345)

# 5b. (Optional) create an admin account for /admin/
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
| `/accounts/register/`, `/accounts/login/` | Sign up and log in |
| `/accounts/dashboard/` | Redirects to the dashboard for your role |
| `/exercises/` | Exercise library (+ `new/`, `<id>/`, `<id>/edit/` for therapists) |
| `/plans/` | Your plans (+ `new/`, `<id>/`, `<id>/edit/`) |
| `/progress/` | Patient progress history |
| `/appointments/` | Appointments (+ `new/` for patients) |
| `/admin/` | Django admin (superuser only) |

## Project structure

```
config/        project settings and main urls
accounts/      custom User (with role), patient/therapist profiles, login, register
core/          public pages (homepage), seed_demo command
exercises/     Exercise model and library pages
plans/         Plan and PlanExercise models, plan pages, adherence index
tracking/      ProgressLog model, daily logging, patient history
appointments/  Appointment model and pages
templates/     base.html, partials/ (navbar, footer, messages), pages
static/        static files (CSS, images)
```

All pages extend `templates/base.html`, so the navbar and footer are written once in `templates/partials/`.

## Database

Our ER diagram has 8 tables: User, PatientProfile, TherapistProfile, Exercise, Plan, PlanExercise, ProgressLog and Appointment.
All eight are implemented.

**Adherence index** = completed sessions / expected sessions x 100 (capped at 100). Expected sessions for each exercise = days per week x days elapsed / 7, rounded up, summed over the plan.

## Running the tests

```bash
python manage.py test
```

## Teamwork rules (Git)

1. Never work directly on `main`. Create a branch for each feature: `git checkout -b feature/exercise-library`
2. Commit small and often with clear messages: `git commit -m "Add Exercise model"`
3. Push your branch and open a **Pull Request** on GitHub. At least one teammate reviews it before merging.
4. Pull the latest `main` before starting new work: `git checkout main` then `git pull`
5. After changing a model, run `python manage.py makemigrations` and **commit the migration file**.
6. Never commit `db.sqlite3`, the `venv/` folder or secrets (they are in `.gitignore`).

## Team

| Name | Responsibility |
|---|---|
| [Member 1] | Authentication and profiles |
| [Member 2] | Exercise library |
| [Member 3] | Plans and assignment |
| [Member 4] | Progress tracking and appointments |

Project guide: [Name]

## Roadmap

- [x] Scope, tech stack and ER diagram
- [x] Project setup, homepage, login system
- [x] Exercise library
- [x] Plans, progress tracking and adherence
- [x] Appointments, tests and polish
- [ ] Project exhibition: 3 December 2026
