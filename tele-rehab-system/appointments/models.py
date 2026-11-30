from django.db import models

from accounts.models import PatientProfile, TherapistProfile


class Appointment(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        CONFIRMED = "confirmed", "Confirmed"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    patient = models.ForeignKey(PatientProfile, on_delete=models.CASCADE, related_name="appointments")
    therapist = models.ForeignKey(TherapistProfile, on_delete=models.CASCADE, related_name="appointments")
    scheduled_at = models.DateTimeField()
    reason = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.REQUESTED)
    meeting_link = models.URLField(blank=True, help_text="Video-call link added by the therapist.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["scheduled_at"]

    def __str__(self):
        return f"{self.patient} with {self.therapist} at {self.scheduled_at:%Y-%m-%d %H:%M}"
