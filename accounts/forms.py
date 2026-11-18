from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db import transaction

from .models import PatientProfile, TherapistProfile, User

# Tailwind classes shared by every text input, so all forms look the same.
INPUT_CLASSES = (
    "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm "
    "focus:border-brand-600 focus:outline-none focus:ring-1 focus:ring-brand-600"
)


def style_fields(form, skip=()):
    """Add Tailwind classes to every field of a form (except the ones in `skip`)."""
    for name, field in form.fields.items():
        if name not in skip:
            field.widget.attrs["class"] = INPUT_CLASSES


class LoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_fields(self)
        self.fields["username"].widget.attrs.update({"placeholder": "Username", "autofocus": True})
        self.fields["password"].widget.attrs.update({"placeholder": "Password"})


class RegisterForm(UserCreationForm):
    full_name = forms.CharField(max_length=100)
    email = forms.EmailField()
    role = forms.ChoiceField(
        choices=User.Role.choices,
        initial=User.Role.PATIENT,
        widget=forms.RadioSelect(attrs={"class": "peer sr-only"}),
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("full_name", "username", "email", "role")

    field_order = ["role", "full_name", "username", "email", "password1", "password2"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        style_fields(self, skip=("role",))

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.role = self.cleaned_data["role"]
        if commit:
            user.save()
            profile_model = TherapistProfile if user.is_therapist else PatientProfile
            profile_model.objects.create(user=user, full_name=self.cleaned_data["full_name"])
        return user
