from datetime import date

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User
from plans.models import Plan, PlanExercise

from .forms import LogForm
from .models import ProgressLog


@role_required(User.Role.PATIENT)
@require_POST
def log_exercise(request, item_id):
    """Save (or update) today's log for one exercise in one of the patient's plans."""
    item = get_object_or_404(
        PlanExercise.objects.select_related("plan"), pk=item_id, plan__patient=request.user.ensure_patient_profile()
    )
    plan, today = item.plan, date.today()
    if not plan.is_active or not (plan.start_date <= today <= plan.end_date):
        messages.error(request, "This plan isn't running today, so it can't be logged.")
        return redirect("plan_detail", pk=plan.pk)

    existing = ProgressLog.objects.filter(plan_exercise=item, date=today).first()
    form = LogForm(request.POST, instance=existing, prefix=f"i{item.id}")
    if form.is_valid():
        log = form.save(commit=False)
        log.plan_exercise, log.date = item, today
        log.save()
        messages.success(request, f"Saved: {item.exercise.name}.")
    else:
        messages.error(request, "Please check the values (pain must be 0 to 10).")
    return redirect("plan_detail", pk=plan.pk)


@role_required(User.Role.PATIENT)
def my_progress(request):
    """Patient's history: adherence per plan and the latest logs."""
    patient = request.user.ensure_patient_profile()
    plans = Plan.objects.filter(patient=patient)
    logs = ProgressLog.objects.filter(plan_exercise__plan__patient=patient).select_related(
        "plan_exercise__exercise", "plan_exercise__plan"
    )
    context = {
        "rows": [{"plan": p, "adherence": p.adherence()} for p in plans],
        "logs": logs[:40],
    }
    return render(request, "tracking/progress.html", context)
