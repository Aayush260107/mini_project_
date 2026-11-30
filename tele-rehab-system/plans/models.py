import math
from datetime import date

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from accounts.models import PatientProfile, TherapistProfile
from exercises.models import Exercise


class Plan(models.Model):
    """An exercise plan a therapist assigns to one patient."""

    therapist = models.ForeignKey(TherapistProfile, on_delete=models.CASCADE, related_name="plans")
    patient = models.ForeignKey(PatientProfile, on_delete=models.CASCADE, related_name="plans")
    title = models.CharField(max_length=120)
    notes = models.TextField(blank=True)
    start_date = models.DateField(default=date.today)
    end_date = models.DateField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} ({self.patient})"

    # ---- adherence ----
    def elapsed_days(self, as_of=None):
        """Days of the plan that have passed (inclusive of today), capped at the end date."""
        as_of = as_of or date.today()
        last = min(as_of, self.end_date)
        return max((last - self.start_date).days + 1, 0)

    def expected_sessions(self, as_of=None):
        """Sessions the patient should have done so far: sum over exercises of days/week x weeks elapsed."""
        days = self.elapsed_days(as_of)
        return sum(math.ceil(item.days_per_week * days / 7) for item in self.items.all())

    def completed_sessions(self, as_of=None):
        as_of = as_of or date.today()
        from tracking.models import ProgressLog

        return ProgressLog.objects.filter(
            plan_exercise__plan=self,
            completed=True,
            date__gte=self.start_date,
            date__lte=min(as_of, self.end_date),
        ).count()

    def adherence(self, as_of=None):
        """Adherence index in percent (0-100), or None if nothing has been due yet."""
        expected = self.expected_sessions(as_of)
        if expected == 0:
            return None
        return min(100, round(100 * self.completed_sessions(as_of) / expected))


class PlanExercise(models.Model):
    """One exercise inside a plan, with its sets, reps and weekly frequency."""

    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="items")
    exercise = models.ForeignKey(Exercise, on_delete=models.PROTECT, related_name="plan_items")
    sets = models.PositiveSmallIntegerField(default=3, validators=[MinValueValidator(1), MaxValueValidator(10)])
    reps = models.PositiveSmallIntegerField(default=10, validators=[MinValueValidator(1), MaxValueValidator(100)])
    days_per_week = models.PositiveSmallIntegerField(
        default=7, validators=[MinValueValidator(1), MaxValueValidator(7)]
    )
    notes = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["plan", "exercise"], name="unique_exercise_per_plan")]

    def __str__(self):
        return f"{self.exercise} in {self.plan}"
