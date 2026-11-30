from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.utils import timezone

from appointments.models import Appointment
from plans.models import Plan

from .decorators import role_required
from .forms import LoginForm, RegisterForm
from .models import User


class CustomLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    # The homepage links here with ?role=therapist to pre-select that option.
    initial_role = request.GET.get("role")
    initial = {"role": initial_role} if initial_role in User.Role.values else {}

    form = RegisterForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)  # log the new user in straight away
        messages.success(request, "Welcome! Your account has been created.")
        return redirect("dashboard")
    return render(request, "accounts/register.html", {"form": form})


@login_required
def dashboard(request):
    """Send each user to the dashboard that matches their role."""
    if request.user.is_therapist:
        return redirect("therapist_dashboard")
    return redirect("patient_dashboard")


@role_required(User.Role.PATIENT)
def patient_dashboard(request):
    patient = request.user.ensure_patient_profile()
    today = timezone.localdate()
    plans = Plan.objects.filter(patient=patient, is_active=True, start_date__lte=today, end_date__gte=today)

    todays = []  # exercises due in running plans, with today's status
    for plan in plans:
        for item in plan.items.select_related("exercise"):
            log = item.logs.filter(date=today).first()
            todays.append({"plan": plan, "item": item, "log": log})
    done = sum(1 for t in todays if t["log"] and t["log"].completed)

    all_plans = Plan.objects.filter(patient=patient)
    values = [v for v in (p.adherence() for p in all_plans) if v is not None]
    context = {
        "todays": todays,
        "done_today": done,
        "overall_adherence": round(sum(values) / len(values)) if values else None,
        "next_appointment": Appointment.objects.filter(
            patient=patient, status=Appointment.Status.CONFIRMED, scheduled_at__gte=timezone.now()
        ).first(),
    }
    return render(request, "dashboards/patient.html", context)


@role_required(User.Role.THERAPIST)
def therapist_dashboard(request):
    therapist = request.user.ensure_therapist_profile()
    plans = Plan.objects.filter(therapist=therapist).select_related("patient")
    rows = [{"plan": p, "adherence": p.adherence()} for p in plans if p.is_active]
    appointments = Appointment.objects.filter(therapist=therapist).select_related("patient")
    context = {
        "rows": rows,
        "patient_count": plans.values("patient").distinct().count(),
        "pending": appointments.filter(status=Appointment.Status.REQUESTED),
        "upcoming": appointments.filter(
            status=Appointment.Status.CONFIRMED, scheduled_at__gte=timezone.now()
        )[:5],
    }
    return render(request, "dashboards/therapist.html", context)
