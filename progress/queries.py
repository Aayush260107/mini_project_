"""All progress calculations in one place, so views and dashboards share the same numbers.

A key idea: progress is counted in "exercise-days". If a plan has 3 exercises and 5 days have
passed, the patient was expected to do 15 exercise-days. Adherence is done / expected.
"""
from datetime import timedelta

from django.db.models import Avg, Max
from django.utils import timezone

from accounts.models import User
from plans.models import Plan, PlanExercise

from .models import ProgressLog

HIGH_PAIN = 7  # pain level (0-10) that a therapist should look at


def todays_items(patient, day=None):
    """The exercises a patient should do today, each with `todays_log` (a ProgressLog or None)."""
    day = day or timezone.localdate()
    items = list(
        PlanExercise.objects.filter(plan__in=Plan.objects.for_patient(patient).current(day))
        .select_related("plan", "exercise")
        .order_by("plan__title", "id")
    )
    logs = {log.plan_exercise_id: log for log in ProgressLog.objects.filter(plan_exercise__in=items, log_date=day)}
    for item in items:
        item.todays_log = logs.get(item.pk)
    return items


def adherence(plans, first_day, last_day):
    """How much of the planned work was done between two dates (inclusive).

    Returns {"expected": n, "done": n, "percent": int or None}. `percent` is None when
    nothing was expected yet (for example a plan that has not started).
    """
    ranges = {}  # plan_exercise id -> (first day, last day) it was expected
    expected = 0
    for item in PlanExercise.objects.filter(plan__in=plans).select_related("plan"):
        start = max(first_day, item.plan.start_date, item.added_on)
        end = min(last_day, item.plan.end_date)
        if end >= start:
            ranges[item.pk] = (start, end)
            expected += (end - start).days + 1

    done_logs = ProgressLog.objects.filter(
        plan_exercise__plan__in=plans, completed=True, log_date__range=(first_day, last_day)
    ).values_list("plan_exercise_id", "log_date")
    done = sum(1 for item_id, day in done_logs if item_id in ranges and ranges[item_id][0] <= day <= ranges[item_id][1])

    percent = round(100 * done / expected) if expected else None
    return {"expected": expected, "done": done, "percent": percent}


def logs_for_plans(plans):
    return ProgressLog.objects.filter(plan_exercise__plan__in=plans).select_related(
        "plan_exercise__exercise", "plan_exercise__plan"
    )


def average_pain(logs):
    """Average pain level of a ProgressLog queryset, rounded to 1 decimal (None if empty)."""
    value = logs.aggregate(avg=Avg("pain_level"))["avg"]
    return round(value, 1) if value is not None else None


def pain_by_day(logs, first_day):
    """Highest pain level per day (days with a log only), ready for the bar chart partial.

    The highest value is used instead of the average, so one painful exercise is not
    hidden by two comfortable ones.
    """
    rows = (
        logs.filter(log_date__gte=first_day)
        .order_by()
        .values("log_date")
        .annotate(level=Max("pain_level"))
        .order_by("log_date")
    )
    return [{"date": row["log_date"], "level": row["level"], "height": max(row["level"] * 10, 5)} for row in rows]


def week_summary(plans, today=None):
    """Adherence and average pain for the last 7 days (today included) across some plans."""
    today = today or timezone.localdate()
    first_day = today - timedelta(days=6)
    logs = logs_for_plans(plans).filter(log_date__range=(first_day, today))
    return {
        **adherence(plans, first_day, today),
        "avg_pain": average_pain(logs),
        "last_log_date": logs_for_plans(plans).aggregate(last=Max("log_date"))["last"],
    }


def plan_rows(plans, today=None):
    """One dict per plan with its overall stats, for the progress pages."""
    today = today or timezone.localdate()
    rows = []
    for plan in plans:
        stats = adherence([plan], plan.start_date, today)
        stats["avg_pain"] = average_pain(logs_for_plans([plan]))
        rows.append({"plan": plan, "stats": stats})
    return rows


# ---------- therapist side ----------

def therapist_patients(therapist):
    """Patients who have at least one plan from this therapist."""
    return (
        User.objects.filter(role=User.Role.PATIENT, plans__therapist=therapist)
        .select_related("patient_profile")
        .distinct()
        .order_by("patient_profile__full_name", "username")
    )


def _therapist_logs(therapist):
    return ProgressLog.objects.filter(plan_exercise__plan__therapist=therapist).select_related(
        "plan_exercise__exercise", "plan_exercise__plan__patient__patient_profile"
    )


def high_pain_logs(therapist, today=None, days=7, limit=8):
    today = today or timezone.localdate()
    since = today - timedelta(days=days - 1)
    return _therapist_logs(therapist).filter(log_date__gte=since, pain_level__gte=HIGH_PAIN).order_by(
        "-log_date", "-pain_level"
    )[:limit]


def recent_activity(therapist, limit=8):
    return _therapist_logs(therapist).order_by("-log_date", "-updated_at")[:limit]


# ---------- dashboard data ----------

def patient_dashboard_data(patient, today=None):
    today = today or timezone.localdate()
    items = todays_items(patient, today)
    done_today = sum(1 for item in items if item.todays_log and item.todays_log.completed)
    plans = Plan.objects.for_patient(patient)
    return {
        "today_total": len(items),
        "today_done": done_today,
        "today_percent": round(100 * done_today / len(items)) if items else 0,
        "current_plans": plans.current(today).with_people(),
        "next_plan": plans.filter(status=Plan.Status.ACTIVE, start_date__gt=today).order_by("start_date").first(),
        "week": week_summary(plans, today),
        "recent_logs": logs_for_plans(plans).order_by("-log_date", "-updated_at")[:5],
    }


def therapist_dashboard_data(therapist, today=None):
    from exercises.models import Exercise  # imported here to keep the module's imports short

    today = today or timezone.localdate()
    plans = Plan.objects.for_therapist(therapist)
    return {
        "patient_count": therapist_patients(therapist).count(),
        "active_plan_count": plans.current(today).count(),
        "exercise_count": Exercise.objects.active().count(),
        "attention_logs": high_pain_logs(therapist, today),
        "recent_logs": recent_activity(therapist),
        "high_pain": HIGH_PAIN,
    }
