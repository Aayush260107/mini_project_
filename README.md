# RehabConnect: Tele-Rehabilitation System



> Prototype for learning purposes. This is not a medical device.

## Features

| Feature 

| Homepage (hero, features, how it works) 
| Sign up / log in / log out with roles (patient or therapist) 
| Role-based dashboards (patients and therapists see different pages)
| Exercise library (add, edit, archive, search, filter) 
| Assigned exercise plans (sets and reps) 
| Progress tracking (completion and pain level)

## Tech stack

- **Frontend:** HTML (Django templates) + Tailwind CSS
- **Backend:** Django 5.2 (Python)
- **Database:** SQL (SQLite during development)
- **Tools:** Git, GitHub, VS Code

## Getting started

You need **Python 3.10 or newer** and **Git**.

```bash
# 1. Clone the repository
git clone https://github.com/Aayush260107/mini_project_.git
cd <mini_project_>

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

# 6. (Optional) load demo data: exercises, a therapist, two patients, plans and a week of logs
python manage.py seed_demo

# 7. Run the development server
python manage.py runserver
```

`seed_demo` only runs while `DEBUG` is on. It creates `demo_therapist`, `demo_arjun` and `demo_kavya`, all with the password `Demo@12345`.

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
| `/exercises/` | Exercise library: search and filter (therapists only) |
| `/exercises/new/`, `/exercises/<id>/`, `/exercises/<id>/edit/` | Add, view and edit an exercise |
| `/plans/` | Therapist: plans I assigned. Patient: my plans |
| `/plans/new/` | Assign a plan to a patient (therapists only) |
| `/plans/<id>/`, `/plans/<id>/edit/` | View a plan (its patient and therapist only), edit it (therapist only) |
| `/progress/today/` | Patient: today's checklist with pain level and notes |
| `/progress/me/` | Patient: my progress (adherence, pain chart, recent entries) |
| `/progress/patients/` | Therapist: my patients with last-7-day numbers |
| `/progress/patients/<id>/` | Therapist: one patient's progress |
| `/admin/` | Django admin (superuser only) |

## Project structure

```
config/        project settings and main urls
accounts/      custom User (with role), patient/therapist profiles, login, register, dashboards
exercises/     Exercise model, forms, library pages
plans/         Plan and PlanExercise models, plan form with exercise rows, plan pages
progress/      ProgressLog model, daily log form, queries.py (all progress numbers), progress pages
core/          public pages (homepage), seed_demo command, test helpers
templates/     base.html, partials/ (navbar, footer, messages), pages
static/        static files (CSS, images)
```

All pages extend `templates/base.html`, so the navbar and footer are written once in `templates/partials/`.

## Database

Our ER diagram has 8 tables: User, PatientProfile, TherapistProfile, Exercise, Plan, PlanExercise, ProgressLog and Appointment.
Implemented so far: `User`, `PatientProfile`, `TherapistProfile`, `Exercise`, `Plan`, `PlanExercise` and `ProgressLog`. `Appointment` comes next.

```
Exercise  1---*  PlanExercise  *---1  Plan  *---1  User (patient)
                      |                   *---1  User (therapist)
                      1
                      |
                      *
                 ProgressLog   (one row per exercise per day)
```

