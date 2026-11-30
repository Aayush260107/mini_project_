from django.conf import settings
from django.db import models


class Exercise(models.Model):
    """One exercise in the shared library. Therapists create them; plans reuse them."""

    class BodyArea(models.TextChoices):
        NECK = "neck", "Neck"
        SHOULDER = "shoulder", "Shoulder"
        BACK = "back", "Back"
        ARM = "arm", "Arm and wrist"
        HIP = "hip", "Hip"
        KNEE = "knee", "Knee"
        ANKLE = "ankle", "Ankle and foot"
        FULL = "full", "Full body"

    class Difficulty(models.TextChoices):
        EASY = "easy", "Easy"
        MODERATE = "moderate", "Moderate"
        HARD = "hard", "Hard"

    name = models.CharField(max_length=100)
    body_area = models.CharField(max_length=10, choices=BodyArea.choices)
    difficulty = models.CharField(max_length=10, choices=Difficulty.choices, default=Difficulty.EASY)
    description = models.CharField(max_length=250, help_text="One-line summary shown in the library.")
    instructions = models.TextField(blank=True, help_text="Step-by-step instructions for the patient.")
    video_url = models.URLField(blank=True, help_text="Optional demo video link.")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="exercises"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
