from django import forms

from .models import ProgressLog

SMALL = "rounded-lg border border-slate-300 px-2 py-1.5 text-sm focus:border-brand-600 focus:outline-none"


class LogForm(forms.ModelForm):
    pain_level = forms.IntegerField(min_value=0, max_value=10, initial=0, label="Pain (0-10)")

    class Meta:
        model = ProgressLog
        fields = ("completed", "pain_level", "notes")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["completed"].initial = True
        self.fields["completed"].label = "Done"
        self.fields["completed"].widget.attrs["class"] = "h-4 w-4 accent-teal"
        self.fields["pain_level"].widget.attrs.update({"class": SMALL + " w-20", "min": 0, "max": 10})
        self.fields["notes"].widget.attrs.update({"class": SMALL + " w-full", "placeholder": "Note (optional)"})
