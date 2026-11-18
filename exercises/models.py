from django.conf import settings
from django.db import models
from django.db.models import Q


class ExerciseQuerySet(models.QuerySet):
    """Reusable library queries. They can be chained:

        Exercise.objects.active().search("knee").for_body_part("knee")
    """

    def active(self):
        return self.filter(is_active=True)

    def search(self, text):
        text = (text or "").strip()
        if not text:
            return self
        return self.filter(Q(title__icontains=text) | Q(description__icontains=text))

    def for_body_part(self, body_part):
        return self.filter(body_part=body_part) if body_part else self

    def for_difficulty(self, difficulty):
        return self.filter(difficulty=difficulty) if difficulty else self


class Exercise(models.Model):
    """One exercise in the shared library (ER diagram: Exercise)."""

    class BodyPart(models.TextChoices):
        NECK = "neck", "Neck"
        SHOULDER = "shoulder", "Shoulder"
        ARM = "arm", "Arm and wrist"
        BACK = "back", "Back"
        HIP = "hip", "Hip"
        KNEE = "knee", "Knee"
        ANKLE = "ankle", "Ankle and foot"
        FULL_BODY = "full_body", "Full body"

    class Difficulty(models.TextChoices):
        EASY = "easy", "Easy"
        MEDIUM = "medium", "Medium"
        HARD = "hard", "Hard"

    title = models.CharField(max_length=120)
    description = models.TextField(blank=True, help_text="What the exercise does and why it helps.")
    instructions = models.TextField(help_text="Write one step per line. Patients see them as a numbered list.")
    body_part = models.CharField(max_length=20, choices=BodyPart.choices)
    difficulty = models.CharField(max_length=10, choices=Difficulty.choices, default=Difficulty.EASY)
    video_url = models.URLField(blank=True, help_text="Optional link to a demo video.")
    # Exercises are archived (is_active=False) instead of deleted, so old plans keep working.
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="exercises_created"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ExerciseQuerySet.as_manager()

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title

    @property
    def instruction_steps(self):
        return [line.strip() for line in self.instructions.splitlines() if line.strip()]

    def can_be_edited_by(self, user):
        """Everyone can use the library, but only the creator (or an admin) can change an exercise."""
        return user.is_superuser or self.created_by_id == user.id
