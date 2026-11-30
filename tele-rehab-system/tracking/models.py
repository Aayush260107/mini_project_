from datetime import date

from django.core.validators import MaxValueValidator
from django.db import models

from plans.models import PlanExercise


class ProgressLog(models.Model):
    """A patient's record for one exercise on one day (completion and pain level)."""

    plan_exercise = models.ForeignKey(PlanExercise, on_delete=models.CASCADE, related_name="logs")
    date = models.DateField(default=date.today)
    completed = models.BooleanField(default=True)
    pain_level = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(10)], help_text="0 = no pain, 10 = worst")
    notes = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]
        constraints = [models.UniqueConstraint(fields=["plan_exercise", "date"], name="one_log_per_exercise_per_day")]

    def __str__(self):
        return f"{self.plan_exercise.exercise} on {self.date}"
