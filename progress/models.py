from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class ProgressLog(models.Model):
    """What a patient did for one plan exercise on one day (ER diagram: ProgressLog).

    There is at most one log per exercise per day. Saving again on the same day updates it.
    """

    plan_exercise = models.ForeignKey("plans.PlanExercise", on_delete=models.CASCADE, related_name="logs")
    log_date = models.DateField(default=timezone.localdate)
    completed = models.BooleanField(default=False)
    pain_level = models.PositiveSmallIntegerField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(10)], help_text="0 = no pain, 10 = worst pain"
    )
    notes = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-log_date", "-updated_at"]
        constraints = [
            models.UniqueConstraint(fields=["plan_exercise", "log_date"], name="one_log_per_exercise_per_day"),
        ]

    def __str__(self):
        return f"{self.plan_exercise} on {self.log_date}"
