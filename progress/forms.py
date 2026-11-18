from django import forms

from accounts.forms import style_fields

from .models import ProgressLog


def _pain_label(level):
    if level == 0:
        return "0 - No pain"
    if level <= 3:
        return f"{level} - Mild"
    if level <= 6:
        return f"{level} - Moderate"
    if level < 10:
        return f"{level} - Severe"
    return "10 - Worst pain"


PAIN_CHOICES = [(level, _pain_label(level)) for level in range(11)]


class ProgressLogForm(forms.ModelForm):
    pain_level = forms.TypedChoiceField(choices=PAIN_CHOICES, coerce=int, initial=0, label="Pain level")

    class Meta:
        model = ProgressLog
        fields = ["completed", "pain_level", "notes"]
        labels = {"completed": "I completed this exercise"}
        widgets = {
            "completed": forms.CheckboxInput(attrs={"class": "h-4 w-4 rounded border-slate-300 accent-brand-600"}),
            "notes": forms.TextInput(attrs={"placeholder": "Optional: how did it feel?"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_fields(self, skip=("completed",))
