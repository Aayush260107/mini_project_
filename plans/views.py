from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import role_required
from accounts.models import User
from progress.queries import adherence, average_pain, logs_for_plans

from .forms import PlanExerciseFormSet, PlanForm
from .models import Plan

therapist_only = role_required(User.Role.THERAPIST)


@login_required
def plan_list(request):
    """Therapists see the plans they made; patients see the plans assigned to them."""
    plans = Plan.objects.with_people().annotate(item_count=Count("items"))
    if request.user.is_therapist:
        plans = plans.for_therapist(request.user)
    else:
        plans = plans.for_patient(request.user)
    return render(request, "plans/plan_list.html", {"plans": plans})


@login_required
def plan_detail(request, pk):
    """Visible to the plan's patient and the therapist who made it. Anyone else gets a 404."""
    visible = Plan.objects.with_people().filter(Q(patient=request.user) | Q(therapist=request.user))
    plan = get_object_or_404(visible, pk=pk)
    today = timezone.localdate()
    stats = adherence([plan], plan.start_date, today)
    stats["avg_pain"] = average_pain(logs_for_plans([plan]))
    context = {
        "plan": plan,
        "items": plan.items.select_related("exercise"),
        "stats": stats,
        "is_therapist_view": plan.therapist_id == request.user.id,
    }
    return render(request, "plans/plan_detail.html", context)


def _save_plan(request, plan, form, formset):
    """Validate both forms together and save them in one transaction. Returns True on success."""
    form_ok = form.is_valid()
    formset_ok = formset.is_valid()  # check both, so all errors are shown at once
    if not (form_ok and formset_ok):
        return False
    with transaction.atomic():
        form.save()
        formset.save()
    return True


@therapist_only
def plan_create(request):
    plan = Plan(therapist=request.user)
    if request.method == "POST":
        form = PlanForm(request.POST, instance=plan)
        formset = PlanExerciseFormSet(request.POST, instance=plan)
        if _save_plan(request, plan, form, formset):
            messages.success(request, f'Plan "{plan.title}" was assigned to {plan.patient.display_name}.')
            return redirect("plan_detail", pk=plan.pk)
    else:
        today = timezone.localdate()
        initial = {"start_date": today, "end_date": today + timedelta(days=13)}
        if request.GET.get("patient"):  # the patient list links here with ?patient=<id>
            initial["patient"] = request.GET["patient"]
        form = PlanForm(instance=plan, initial=initial)
        formset = PlanExerciseFormSet(instance=plan)
    return render(request, "plans/plan_form.html", {"form": form, "formset": formset, "plan": None})


@therapist_only
def plan_update(request, pk):
    plan = get_object_or_404(Plan.objects.for_therapist(request.user), pk=pk)
    if request.method == "POST":
        form = PlanForm(request.POST, instance=plan)
        formset = PlanExerciseFormSet(request.POST, instance=plan)
        if _save_plan(request, plan, form, formset):
            messages.success(request, "Plan updated.")
            return redirect("plan_detail", pk=plan.pk)
    else:
        form = PlanForm(instance=plan)
        formset = PlanExerciseFormSet(instance=plan)
    return render(request, "plans/plan_form.html", {"form": form, "formset": formset, "plan": plan})
