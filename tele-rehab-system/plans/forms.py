from django import forms
from django.forms import inlineformset_factory

from accounts.forms import style_fields

from .models import Plan, PlanExercise


class PlanForm(forms.ModelForm):
    class Meta:
        model = Plan
        fields = ("patient", "title", "start_date", "end_date", "notes")
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "end_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_fields(self)

    def clean(self):
        data = super().clean()
        start, end = data.get("start_date"), data.get("end_date")
        if start and end and end < start:
            self.add_error("end_date", "End date can't be before the start date.")
        return data


class PlanExerciseForm(forms.ModelForm):
    class Meta:
        model = PlanExercise
        fields = ("exercise", "sets", "reps", "days_per_week", "notes")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_fields(self)


PlanExerciseFormSet = inlineformset_factory(
    Plan, PlanExercise, form=PlanExerciseForm, extra=2, min_num=1, validate_min=True, can_delete=True
)
