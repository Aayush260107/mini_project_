"""Small helpers shared by the tests of several apps."""
from datetime import timedelta

from django.utils import timezone

from accounts.models import PatientProfile, TherapistProfile, User
from exercises.models import Exercise
from plans.models import Plan, PlanExercise

PASSWORD = "Str0ng-pass-123"


def make_patient(username="arjun", full_name="Arjun Kumar"):
    user = User.objects.create_user(username, f"{username}@example.com", PASSWORD, role=User.Role.PATIENT)
    PatientProfile.objects.create(user=user, full_name=full_name)
    return user


def make_therapist(username="meera", full_name="Dr. Meera Nair"):
    user = User.objects.create_user(username, f"{username}@example.com", PASSWORD, role=User.Role.THERAPIST)
    TherapistProfile.objects.create(user=user, full_name=full_name)
    return user


def make_exercise(title="Quad sets", created_by=None, **kwargs):
    defaults = {"instructions": "Step one\nStep two", "body_part": Exercise.BodyPart.KNEE}
    defaults.update(kwargs)
    return Exercise.objects.create(title=title, created_by=created_by, **defaults)


def make_plan(patient, therapist, exercises=(), start_offset=0, length=14, **kwargs):
    """A plan that starts `start_offset` days from today (negative = in the past).

    Exercises are added with `added_on` = the plan start, as if they were there from day one.
    """
    today = timezone.localdate()
    start = today + timedelta(days=start_offset)
    plan = Plan.objects.create(
        title=kwargs.pop("title", "Knee plan"),
        patient=patient,
        therapist=therapist,
        start_date=start,
        end_date=start + timedelta(days=length - 1),
        **kwargs,
    )
    items = [PlanExercise.objects.create(plan=plan, exercise=e, added_on=start) for e in exercises]
    return plan, items
