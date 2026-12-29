import uuid

from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordResetForm,
    UserCreationForm,
)

from .models import MEMBERS, Stock, Submission, User


class Login(AuthenticationForm):
    username = forms.EmailField(
        label="Email", widget=forms.EmailInput(attrs={"autocomplete": "email"})
    )
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Check your email and password and try again.",
    }

    def clean_username(self):
        return self.cleaned_data["username"].lower()


class Recovery(PasswordResetForm):
    def clean_email(self):
        return self.cleaned_data["email"].lower()


class Signup(UserCreationForm):
    first_name = forms.CharField(label="Display name", max_length=60)
    role = forms.ChoiceField(
        label="Account type", choices=[(r, r.title()) for r in MEMBERS]
    )

    class Meta:
        model = User
        fields = ("role", "first_name", "email", "group")
        help_texts = {"group": "Required for donors. Patients can leave this blank."}

    def clean_email(self):
        value = self.cleaned_data["email"].lower()
        if User.objects.filter(email=value).exists():
            raise forms.ValidationError("This email is unavailable. Try signing in.")
        return value

    def clean(self):
        data = super().clean()
        if data.get("role") == "donor" and not data.get("group"):
            self.add_error("group", "Choose your blood group.")
        return data


class Profile(forms.ModelForm):
    first_name = forms.CharField(label="Display name", max_length=60)

    class Meta:
        model = User
        fields = ("first_name", "group")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.is_superuser:
            del self.fields["group"]
        elif self.instance.role == "donor":
            self.fields["group"].required = True


class Entry(forms.ModelForm):
    units = forms.IntegerField(label="Units", min_value=1, max_value=100)
    token = forms.UUIDField(initial=uuid.uuid4, widget=forms.HiddenInput)

    class Meta:
        model = Submission
        fields = ("group", "units")

    def __init__(self, *args, donor=None, **kwargs):
        super().__init__(*args, **kwargs)
        if donor:
            self.fields["group"].initial = donor.group
            self.fields["group"].disabled = True
            self.fields["units"].initial = 1


class Change(forms.Form):
    token = forms.UUIDField(initial=uuid.uuid4, widget=forms.HiddenInput)
    group = forms.ModelChoiceField(label="Blood group", queryset=Stock.objects.all())
    delta = forms.IntegerField(
        label="Unit change",
        min_value=-10000,
        max_value=10000,
        help_text="Use a negative number to remove units.",
    )
    reason = forms.CharField(max_length=200)


class Review(forms.Form):
    status = forms.ChoiceField(
        label="Decision", choices=[("Approved", "Approve"), ("Rejected", "Reject")]
    )
    reason = forms.CharField(
        label="Reason (required to reject)", required=False, max_length=200
    )


class Cancel(forms.Form):
    status = forms.ChoiceField(
        choices=[("Cancelled", "Cancel")], required=False, widget=forms.HiddenInput
    )
