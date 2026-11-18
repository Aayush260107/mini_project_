from django import forms

from accounts.forms import INPUT_CLASSES, style_fields

from .models import Exercise


class ExerciseForm(forms.ModelForm):
    class Meta:
        model = Exercise
        fields = ["title", "body_part", "difficulty", "description", "instructions", "video_url"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "instructions": forms.Textarea(attrs={"rows": 6, "placeholder": "Lie on your back\nBend your knee\n..."}),
            "video_url": forms.URLInput(attrs={"placeholder": "https://"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_fields(self)

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        duplicates = Exercise.objects.filter(title__iexact=title).exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("An exercise with this name already exists in the library.")
        return title


class ExerciseFilterForm(forms.Form):
    """Search box and filters on the library page (sent with GET, so the URL can be shared)."""

    q = forms.CharField(required=False, label="Search", widget=forms.TextInput(attrs={"placeholder": "Search by name"}))
    body_part = forms.ChoiceField(
        required=False, label="Body part", choices=[("", "All body parts")] + Exercise.BodyPart.choices
    )
    difficulty = forms.ChoiceField(
        required=False, label="Difficulty", choices=[("", "Any difficulty")] + Exercise.Difficulty.choices
    )
    show_archived = forms.BooleanField(
        required=False,
        label="Show archived",
        widget=forms.CheckboxInput(attrs={"class": "h-4 w-4 rounded border-slate-300 accent-brand-600"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_fields(self, skip=("show_archived",))
