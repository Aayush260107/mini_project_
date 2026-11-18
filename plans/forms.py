from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.forms import BaseInlineFormSet, inlineformset_factory
from django.utils import timezone

from accounts.forms import style_fields
from accounts.models import User
from exercises.models import Exercise

from .models import Plan, PlanExercise


class PatientChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, user):
        return f"{user.display_name} ({user.username})"


class PlanForm(forms.ModelForm):
    patient = PatientChoiceField(queryset=User.objects.none(), empty_label="Choose a patient")

    class Meta:
        model = Plan
        fields = ["patient", "title", "notes", "start_date", "end_date", "status"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "For example: Knee recovery, week 1-2"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
            "start_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "end_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
        }
        help_texts = {"status": "Marking a plan completed ends it today."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["patient"].queryset = (
            User.objects.filter(role=User.Role.PATIENT, is_active=True)
            .select_related("patient_profile")
            .order_by("patient_profile__full_name", "username")
        )
        style_fields(self)
        if self.instance.pk:
            self.fields["patient"].disabled = True  # a plan stays with the patient it was made for
        else:
            del self.fields["status"]  # new plans are always active

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start_date"), cleaned.get("end_date")
        if start and end:
            if end < start:
                self.add_error("end_date", "The end date cannot be before the start date.")
            elif not self.instance.pk and start < timezone.localdate():
                self.add_error("start_date", "The start date cannot be in the past.")
        return cleaned


class PlanExerciseForm(forms.ModelForm):
    class Meta:
        model = PlanExercise
        fields = ["exercise", "sets", "reps", "notes"]
        widgets = {
            "sets": forms.NumberInput(attrs={"min": 1, "max": 10}),
            "reps": forms.NumberInput(attrs={"min": 1, "max": 100}),
            "notes": forms.TextInput(attrs={"placeholder": "Optional tip"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_fields(self)
        queryset = Exercise.objects.active()
        if self.instance.pk:
            # Editing a plan: keep an exercise visible even if it was archived after being added.
            queryset = Exercise.objects.filter(Q(is_active=True) | Q(pk=self.instance.exercise_id))
        field = self.fields["exercise"]
        field.queryset = queryset.order_by("title")
        field.empty_label = "Choose an exercise"
        field.label_from_instance = lambda e: f"{e.title} ({e.get_body_part_display()})"


class BasePlanExerciseFormSet(BaseInlineFormSet):
    default_error_messages = {
        **BaseInlineFormSet.default_error_messages,
        "too_few_forms": "Add at least one exercise to the plan.",
    }

    def clean(self):
        if any(self.errors):
            return  # fix the field errors first
        # Our own duplicate check runs before Django's generic one, so the message is clearer.
        seen = set()
        for form in self.forms:
            if self.can_delete and self._should_delete_form(form):
                continue
            exercise = form.cleaned_data.get("exercise")
            if exercise is None:
                continue
            if exercise.pk in seen:
                raise ValidationError(f'"{exercise.title}" is in the plan twice. Keep one row per exercise.')
            seen.add(exercise.pk)
        super().clean()


PlanExerciseFormSet = inlineformset_factory(
    Plan,
    PlanExercise,
    form=PlanExerciseForm,
    formset=BasePlanExerciseFormSet,
    extra=0,
    min_num=1,
    validate_min=True,
    can_delete=True,
)
