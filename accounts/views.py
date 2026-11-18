from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render

from progress.queries import patient_dashboard_data, therapist_dashboard_data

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
    return render(request, "dashboards/patient.html", patient_dashboard_data(request.user))


@role_required(User.Role.THERAPIST)
def therapist_dashboard(request):
    return render(request, "dashboards/therapist.html", therapist_dashboard_data(request.user))
