from django import forms
from django.utils import timezone

from accounts.forms import style_fields
from accounts.models import TherapistProfile

from .models import Appointment


class AppointmentRequestForm(forms.ModelForm):
    therapist = forms.ModelChoiceField(queryset=TherapistProfile.objects.all())

    class Meta:
        model = Appointment
        fields = ("therapist", "scheduled_at", "reason")
        widgets = {"scheduled_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")}
        labels = {"scheduled_at": "Preferred date and time"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["scheduled_at"].input_formats = ["%Y-%m-%dT%H:%M"]
        style_fields(self)

    def clean_scheduled_at(self):
        when = self.cleaned_data["scheduled_at"]
        if when <= timezone.now():
            raise forms.ValidationError("Please choose a time in the future.")
        return when


class ConfirmForm(forms.Form):
    meeting_link = forms.URLField(required=False, label="Video-call link")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_fields(self)
        self.fields["meeting_link"].widget.attrs["placeholder"] = "https://meet.example.com/..."
