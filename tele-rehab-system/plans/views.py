from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User
from tracking.forms import LogForm
from tracking.models import ProgressLog

from .forms import PlanExerciseFormSet, PlanForm
from .models import Plan


def _own_plan_or_404(user, pk):
    """A plan is visible only to its therapist and its patient."""
    plan = get_object_or_404(Plan.objects.select_related("patient", "therapist"), pk=pk)
    if user.is_therapist and plan.therapist.user_id == user.id:
        return plan
    if user.is_patient and plan.patient.user_id == user.id:
        return plan
    raise Http404


@login_required
def plan_list(request):
    if request.user.is_therapist:
        plans = Plan.objects.filter(therapist=request.user.ensure_therapist_profile()).select_related("patient")
    else:
        plans = Plan.objects.filter(patient=request.user.ensure_patient_profile()).select_related("therapist")
    rows = [{"plan": p, "adherence": p.adherence()} for p in plans]
    return render(request, "plans/list.html", {"rows": rows})


@role_required(User.Role.THERAPIST)
def plan_create(request):
    plan = Plan(therapist=request.user.ensure_therapist_profile())
    form = PlanForm(request.POST or None, instance=plan)
    formset = PlanExerciseFormSet(request.POST or None, instance=plan)
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        with transaction.atomic():
            form.save()
            formset.save()
        messages.success(request, "Plan assigned to the patient.")
        return redirect("plan_detail", pk=plan.pk)
    return render(request, "plans/form.html", {"form": form, "formset": formset, "title": "Create a plan"})


@role_required(User.Role.THERAPIST)
def plan_edit(request, pk):
    plan = _own_plan_or_404(request.user, pk)
    form = PlanForm(request.POST or None, instance=plan)
    formset = PlanExerciseFormSet(request.POST or None, instance=plan)
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        with transaction.atomic():
            form.save()
            formset.save()
        messages.success(request, "Plan updated.")
        return redirect("plan_detail", pk=plan.pk)
    return render(request, "plans/form.html", {"form": form, "formset": formset, "title": "Edit plan"})


@login_required
def plan_detail(request, pk):
    plan = _own_plan_or_404(request.user, pk)
    today = date.today()
    items = list(plan.items.select_related("exercise"))
    logs = ProgressLog.objects.filter(plan_exercise__plan=plan).select_related("plan_exercise__exercise")
    todays = {log.plan_exercise_id: log for log in logs if log.date == today}
    for item in items:
        item.today_log = todays.get(item.id)
        item.log_form = LogForm(instance=item.today_log, prefix=f"i{item.id}")
    context = {
        "plan": plan,
        "items": items,
        "logs": logs[:30],
        "adherence": plan.adherence(),
        "expected": plan.expected_sessions(),
        "completed": plan.completed_sessions(),
        "can_log": request.user.is_patient and plan.is_active and plan.start_date <= today <= plan.end_date,
    }
    return render(request, "plans/detail.html", context)


@role_required(User.Role.THERAPIST)
@require_POST
def plan_toggle_active(request, pk):
    plan = _own_plan_or_404(request.user, pk)
    plan.is_active = not plan.is_active
    plan.save(update_fields=["is_active"])
    messages.success(request, "Plan reactivated." if plan.is_active else "Plan marked as finished.")
    return redirect("plan_detail", pk=pk)


@role_required(User.Role.THERAPIST)
@require_POST
def plan_delete(request, pk):
    _own_plan_or_404(request.user, pk).delete()
    messages.success(request, "Plan deleted.")
    return redirect("plan_list")
