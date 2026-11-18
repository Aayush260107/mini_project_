from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


class PlanQuerySet(models.QuerySet):
    def for_patient(self, user):
        return self.filter(patient=user)

    def for_therapist(self, user):
        return self.filter(therapist=user)

    def current(self, day=None):
        """Plans a patient should be following on `day` (today by default)."""
        day = day or timezone.localdate()
        return self.filter(status=Plan.Status.ACTIVE, start_date__lte=day, end_date__gte=day)

    def with_people(self):
        """Load patient and therapist (and their profiles) in the same query as the plan."""
        return self.select_related("patient__patient_profile", "therapist__therapist_profile")


class Plan(models.Model):
    """An exercise plan that a therapist assigns to one patient (ER diagram: Plan)."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"

    title = models.CharField(max_length=120)
    notes = models.TextField(blank=True, help_text="Goals or advice for the patient.")
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="plans")
    # PROTECT: a therapist account cannot be deleted while it still owns plans (keeps patient history safe).
    therapist = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="plans_created")
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = PlanQuerySet.as_manager()

    class Meta:
        ordering = ["-start_date", "-id"]
        constraints = [
            models.CheckConstraint(check=Q(end_date__gte=F("start_date")), name="plan_end_not_before_start"),
        ]

    def __str__(self):
        return f"{self.title} ({self.patient})"

    def save(self, *args, **kwargs):
        # Finishing a plan early ends it today, so no exercises are "missed" after it was completed.
        today = timezone.localdate()
        if self.status == self.Status.COMPLETED and self.end_date > today:
            self.end_date = max(today, self.start_date)
        super().save(*args, **kwargs)

    @property
    def state(self):
        """'upcoming', 'active' or 'ended'. Used for the coloured badge in the templates."""
        today = timezone.localdate()
        if self.status == self.Status.COMPLETED or self.end_date < today:
            return "ended"
        if self.start_date > today:
            return "upcoming"
        return "active"

    @property
    def duration_days(self):
        return (self.end_date - self.start_date).days + 1


class PlanExercise(models.Model):
    """One exercise inside a plan, with the sets and reps to do each day (ER diagram: PlanExercise)."""

    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="items")
    # PROTECT: an exercise used in a plan can only be archived, never deleted.
    exercise = models.ForeignKey("exercises.Exercise", on_delete=models.PROTECT, related_name="plan_items")
    sets = models.PositiveSmallIntegerField(default=3, validators=[MinValueValidator(1), MaxValueValidator(10)])
    reps = models.PositiveSmallIntegerField(default=10, validators=[MinValueValidator(1), MaxValueValidator(100)])
    notes = models.CharField(max_length=200, blank=True, help_text="Short tip, for example: do it slowly.")
    # The day this exercise joined the plan. Progress counts it from this day, so adding an
    # exercise in week 2 does not make week 1 look like missed days.
    added_on = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["plan", "exercise"], name="one_row_per_exercise_in_plan"),
        ]

    def __str__(self):
        return f"{self.exercise} in {self.plan}"

    @property
    def prescription(self):
        return f"{self.sets} x {self.reps}"
