from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Login account. Extends Django's User with a role (see ER diagram)."""

    class Role(models.TextChoices):
        PATIENT = "patient", "Patient"
        THERAPIST = "therapist", "Therapist"

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.PATIENT)

    @property
    def is_patient(self):
        return self.role == self.Role.PATIENT

    @property
    def is_therapist(self):
        return self.role == self.Role.THERAPIST

    def ensure_patient_profile(self):
        """Profile of a patient; created on the fly for accounts made in /admin/ without one."""
        profile, _ = PatientProfile.objects.get_or_create(user=self, defaults={"full_name": self.get_full_name() or self.username})
        return profile

    def ensure_therapist_profile(self):
        profile, _ = TherapistProfile.objects.get_or_create(user=self, defaults={"full_name": self.get_full_name() or self.username})
        return profile

    @property
    def display_name(self):
        """Name to show in the UI: profile full name if available, else username."""
        for attr in ("patient_profile", "therapist_profile"):
            profile = getattr(self, attr, None)  # missing profile -> None
            if profile is not None and profile.full_name:
                return profile.full_name
        return self.get_full_name() or self.username


class PatientProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="patient_profile")
    full_name = models.CharField(max_length=100)
    age = models.PositiveIntegerField(null=True, blank=True)
    phone = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return self.full_name


class TherapistProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="therapist_profile")
    full_name = models.CharField(max_length=100)
    specialization = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return self.full_name
