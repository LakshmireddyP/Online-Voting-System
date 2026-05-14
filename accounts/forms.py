from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


def normalize_voter_id(voter_id):
    return voter_id.strip().upper()


class UserDuplicateValidationMixin:
    def _matching_users(self, **filters):
        queryset = User.objects.filter(**filters)
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        return queryset

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if self._matching_users(username__iexact=username).exists():
            raise forms.ValidationError("This username is already registered.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if self._matching_users(email__iexact=email).exists():
            raise forms.ValidationError("This email address is already registered.")
        return email

    def clean_voter_id(self):
        voter_id = normalize_voter_id(self.cleaned_data["voter_id"])
        if self._matching_users(voter_id__iexact=voter_id).exists():
            raise forms.ValidationError("This voter ID is already registered.")
        return voter_id


class VoterRegistrationForm(UserDuplicateValidationMixin, UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = (
            "first_name",
            "last_name",
            "username",
            "email",
            "voter_id",
            "department",
            "phone_number",
        )

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.VOTER
        user.is_verified = False
        if commit:
            user.save()
        return user


class ProfileUpdateForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance = kwargs.get("instance", self.instance)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        queryset = User.objects.filter(email__iexact=email)
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise forms.ValidationError("This email address is already registered.")
        return email

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "department", "phone_number")
