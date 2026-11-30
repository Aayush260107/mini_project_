from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User

from .forms import AppointmentRequestForm, ConfirmForm
from .models import Appointment


@login_required
def appointment_list(request):
    user = request.user
    if user.is_therapist:
        appointments = Appointment.objects.filter(therapist=user.ensure_therapist_profile()).select_related("patient")
    else:
        appointments = Appointment.objects.filter(patient=user.ensure_patient_profile()).select_related("therapist")
    for appt in appointments:
        appt.confirm_form = ConfirmForm(initial={"meeting_link": appt.meeting_link}) if user.is_therapist else None
    return render(request, "appointments/list.html", {"appointments": appointments})


@role_required(User.Role.PATIENT)
def appointment_request(request):
    form = AppointmentRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        appt = form.save(commit=False)
        appt.patient = request.user.ensure_patient_profile()
        appt.save()
        messages.success(request, "Appointment requested. Your therapist will confirm it.")
        return redirect("appointment_list")
    return render(request, "appointments/request.html", {"form": form})


def _mine_or_404(user, pk):
    appt = get_object_or_404(Appointment, pk=pk)
    owner_id = appt.therapist.user_id if user.is_therapist else appt.patient.user_id
    if owner_id != user.id:
        raise Http404
    return appt


@role_required(User.Role.THERAPIST)
@require_POST
def appointment_confirm(request, pk):
    appt = _mine_or_404(request.user, pk)
    form = ConfirmForm(request.POST)
    if form.is_valid() and appt.status in (Appointment.Status.REQUESTED, Appointment.Status.CONFIRMED):
        appt.status = Appointment.Status.CONFIRMED
        appt.meeting_link = form.cleaned_data["meeting_link"]
        appt.save(update_fields=["status", "meeting_link"])
        messages.success(request, "Appointment confirmed.")
    else:
        messages.error(request, "Enter a valid link (starting with https://).")
    return redirect("appointment_list")


@role_required(User.Role.THERAPIST)
@require_POST
def appointment_complete(request, pk):
    appt = _mine_or_404(request.user, pk)
    if appt.status == Appointment.Status.CONFIRMED:
        appt.status = Appointment.Status.COMPLETED
        appt.save(update_fields=["status"])
        messages.success(request, "Marked as completed.")
    return redirect("appointment_list")


@login_required
@require_POST
def appointment_cancel(request, pk):
    appt = _mine_or_404(request.user, pk)
    if appt.status in (Appointment.Status.REQUESTED, Appointment.Status.CONFIRMED):
        appt.status = Appointment.Status.CANCELLED
        appt.save(update_fields=["status"])
        messages.success(request, "Appointment cancelled.")
    return redirect("appointment_list")
