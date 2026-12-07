from django import forms
from django.contrib.auth.forms import AuthenticationForm, BaseUserCreationForm
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction


class EmailRegistrationForm(BaseUserCreationForm):
    email = forms.EmailField(
        max_length=150, widget=forms.EmailInput(attrs={"autocomplete": "email"})
    )

    class Meta:
        model = User
        fields = ("email",)

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if (
            User.objects.filter(username__iexact=email).exists()
            or User.objects.filter(email__iexact=email).exists()
        ):
            raise forms.ValidationError("This email is already registered.")
        return email

    def save(self):
        user = super().save(commit=False)
        # The normalized email uses Django's existing unique login identifier.
        user.username = self.cleaned_data["email"]
        try:
            with transaction.atomic():
                user.save()
        except IntegrityError:
            self.add_error("email", "This email is already registered.")
            return None
        return user


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label="Email",
        max_length=150,
        widget=forms.TextInput(
            attrs={"autocomplete": "username", "inputmode": "email"}
        ),
    )

    def clean_username(self):
        identifier = self.cleaned_data["username"]
        if "@" in identifier:
            return identifier.lower()
        return identifier
