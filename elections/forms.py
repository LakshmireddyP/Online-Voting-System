from django import forms
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from .models import Candidate, CandidateApplication, Election, Position, Vote


class DateTimeLocalInput(forms.DateTimeInput):
    input_type = "datetime-local"


class ElectionForm(forms.ModelForm):
    class Meta:
        model = Election
        fields = (
            "title",
            "description",
            "start_time",
            "end_time",
            "is_published",
            "allow_live_results",
            "results_published",
        )
        widgets = {
            "start_time": DateTimeLocalInput(),
            "end_time": DateTimeLocalInput(),
        }


class PositionForm(forms.ModelForm):
    class Meta:
        model = Position
        fields = ("title", "description", "display_order")


class CandidateForm(forms.ModelForm):
    class Meta:
        model = Candidate
        fields = ("full_name", "short_bio", "manifesto", "photo_url")


class CandidateApplicationForm(forms.ModelForm):
    class Meta:
        model = CandidateApplication
        fields = ("position", "display_name", "short_bio", "manifesto", "photo_url")

    def __init__(self, *args, user, election, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.election = election
        self.fields["position"].queryset = election.positions.exclude(
            candidate_applications__applicant=user
        )
        self.fields["display_name"].initial = user.full_name

    def clean_position(self):
        position = self.cleaned_data["position"]
        if position.election_id != self.election.pk:
            raise ValidationError("Invalid position selected for this election.")
        return position

    def save(self, applicant, election):
        application = super().save(commit=False)
        application.applicant = applicant
        application.election = election
        application.save()
        return application


class BallotForm(forms.Form):
    def __init__(self, *args, election, **kwargs):
        super().__init__(*args, **kwargs)
        self.election = election
        self.position_fields = []
        for position in election.positions.prefetch_related("candidates"):
            field_name = self.field_name(position.pk)
            self.fields[field_name] = forms.ModelChoiceField(
                label=position.title,
                queryset=position.candidates.all(),
                widget=forms.RadioSelect,
                empty_label=None,
                help_text=position.description or "Select one candidate.",
            )
            self.position_fields.append((position, field_name))

    @staticmethod
    def field_name(position_id):
        return f"position_{position_id}"

    def clean(self):
        cleaned_data = super().clean()
        for position, field_name in self.position_fields:
            candidate = cleaned_data.get(field_name)
            if candidate and candidate.position_id != position.id:
                raise ValidationError("Invalid candidate selected for one of the positions.")
        return cleaned_data

    def save(self, voter):
        if self.election.has_voter_voted(voter):
            raise ValidationError("Your ballot has already been submitted.")

        try:
            with transaction.atomic():
                for position, field_name in self.position_fields:
                    Vote.objects.create(
                        election=self.election,
                        position=position,
                        candidate=self.cleaned_data[field_name],
                        voter=voter,
                    )
        except IntegrityError as exc:
            raise ValidationError("Your ballot could not be saved because a duplicate vote was detected.") from exc
