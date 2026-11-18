from datetime import timedelta

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User
from plans.models import Plan, PlanExercise

from .forms import ProgressLogForm
from .models import ProgressLog
from .queries import (
    average_pain,
    logs_for_plans,
    pain_by_day,
    plan_rows,
    therapist_patients,
    todays_items,
    week_summary,
)

patient_only = role_required(User.Role.PATIENT)
therapist_only = role_required(User.Role.THERAPIST)

CHART_DAYS = 14


# ---------- patient pages ----------

@patient_only
def today_plan(request):
    """The daily checklist: every exercise due today with a small log form."""
    today = timezone.localdate()
    items = todays_items(request.user, today)
    for item in items:
        # prefix keeps the field names/ids of the different forms on this page apart
        item.form = ProgressLogForm(instance=item.todays_log, prefix=str(item.pk))
    done = sum(1 for item in items if item.todays_log and item.todays_log.completed)
    next_plan = (
        Plan.objects.for_patient(request.user)
        .filter(status=Plan.Status.ACTIVE, start_date__gt=today)
        .order_by("start_date")
        .first()
    )
    context = {
        "today": today,
        "items": items,
        "done": done,
        "total": len(items),
        "percent": round(100 * done / len(items)) if items else 0,
        "next_plan": next_plan,
    }
    return render(request, "progress/today.html", context)


@patient_only
@require_POST
def log_exercise(request, item_id):
    """Save (or update) today's log for one exercise. Only for your own, currently running plans."""
    today = timezone.localdate()
    item = get_object_or_404(
        PlanExercise.objects.filter(plan__in=Plan.objects.for_patient(request.user).current(today)), pk=item_id
    )
    form = ProgressLogForm(request.POST, prefix=str(item.pk))
    if form.is_valid():
        # update_or_create keeps it to one log per exercise per day, even on a double click
        ProgressLog.objects.update_or_create(plan_exercise=item, log_date=today, defaults=form.cleaned_data)
        messages.success(request, f"Saved: {item.exercise.title}.")
    else:
        messages.error(request, "Could not save that entry. Please try again.")
    return redirect("today_plan")


@patient_only
def my_progress(request):
    today = timezone.localdate()
    plans = Plan.objects.for_patient(request.user).with_people()
    logs = logs_for_plans(plans)
    context = {
        "week": week_summary(plans, today),
        "rows": plan_rows(plans, today),
        "chart": pain_by_day(logs, today - timedelta(days=CHART_DAYS - 1)),
        "chart_days": CHART_DAYS,
        "logs": logs[:20],
    }
    return render(request, "progress/my_progress.html", context)


# ---------- therapist pages ----------

@therapist_only
def patient_list(request):
    today = timezone.localdate()
    rows = []
    for patient in therapist_patients(request.user):
        plans = Plan.objects.for_therapist(request.user).filter(patient=patient)
        rows.append(
            {
                "patient": patient,
                "active_plans": plans.current(today).count(),
                "week": week_summary(plans, today),
            }
        )
    return render(request, "progress/patient_list.html", {"rows": rows})


@therapist_only
def patient_progress(request, patient_id):
    """Progress of one patient, limited to the plans made by the logged-in therapist."""
    today = timezone.localdate()
    patient = get_object_or_404(therapist_patients(request.user), pk=patient_id)
    plans = Plan.objects.for_therapist(request.user).filter(patient=patient)
    logs = logs_for_plans(plans)
    context = {
        "patient": patient,
        "week": week_summary(plans, today),
        "rows": plan_rows(plans, today),
        "chart": pain_by_day(logs, today - timedelta(days=CHART_DAYS - 1)),
        "chart_days": CHART_DAYS,
        "logs": logs[:30],
        "overall_pain": average_pain(logs),
    }
    return render(request, "progress/patient_progress.html", context)
