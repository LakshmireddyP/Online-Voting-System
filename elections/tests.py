from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from .forms import BallotForm
from .models import Candidate, Election, Position, Vote


class VotingFlowTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin",
            email="admin@example.com",
            voter_id="ADMIN-001",
            password="Admin@12345",
            is_staff=True,
            is_superuser=True,
        )
        self.voter = User.objects.create_user(
            username="voter1",
            email="voter1@example.com",
            voter_id="VOTER-001",
            password="Vote@12345",
            is_verified=True,
        )
        now = timezone.now()
        self.election = Election.objects.create(
            title="Test Election",
            description="Election for tests",
            start_time=now - timedelta(hours=1),
            end_time=now + timedelta(hours=2),
            is_published=True,
            created_by=self.admin,
        )
        self.position_one = Position.objects.create(
            election=self.election,
            title="President",
            display_order=1,
        )
        self.position_two = Position.objects.create(
            election=self.election,
            title="Secretary",
            display_order=2,
        )
        self.candidate_one = Candidate.objects.create(
            position=self.position_one,
            full_name="Alice",
        )
        self.candidate_two = Candidate.objects.create(
            position=self.position_one,
            full_name="Bob",
        )
        self.candidate_three = Candidate.objects.create(
            position=self.position_two,
            full_name="Carol",
        )
        self.candidate_four = Candidate.objects.create(
            position=self.position_two,
            full_name="Dave",
        )

    def test_verified_voter_can_cast_only_one_ballot(self):
        self.client.login(username="voter1", password="Vote@12345")
        response = self.client.post(
            reverse("elections:ballot", kwargs={"slug": self.election.slug}),
            {
                f"position_{self.position_one.pk}": self.candidate_one.pk,
                f"position_{self.position_two.pk}": self.candidate_three.pk,
            },
        )

        self.assertRedirects(response, reverse("accounts:dashboard"))
        self.assertEqual(Vote.objects.filter(voter=self.voter, election=self.election).count(), 2)

        second_response = self.client.post(
            reverse("elections:ballot", kwargs={"slug": self.election.slug}),
            {
                f"position_{self.position_one.pk}": self.candidate_two.pk,
                f"position_{self.position_two.pk}": self.candidate_four.pk,
            },
        )
        self.assertRedirects(second_response, reverse("elections:detail", kwargs={"slug": self.election.slug}))
        self.assertEqual(Vote.objects.filter(voter=self.voter, election=self.election).count(), 2)

    def test_results_hidden_until_election_closes(self):
        Vote.objects.create(
            election=self.election,
            position=self.position_one,
            candidate=self.candidate_one,
            voter=self.voter,
        )
        Vote.objects.create(
            election=self.election,
            position=self.position_two,
            candidate=self.candidate_three,
            voter=self.voter,
        )

        self.client.login(username="voter1", password="Vote@12345")
        locked_response = self.client.get(
            reverse("elections:results", kwargs={"slug": self.election.slug})
        )
        self.assertEqual(locked_response.status_code, 403)

        self.election.end_time = timezone.now() - timedelta(minutes=1)
        self.election.results_published = True
        self.election.save()

        open_response = self.client.get(
            reverse("elections:results", kwargs={"slug": self.election.slug})
        )
        self.assertEqual(open_response.status_code, 200)

    def test_ballot_form_rejects_duplicate_submission(self):
        Vote.objects.create(
            election=self.election,
            position=self.position_one,
            candidate=self.candidate_one,
            voter=self.voter,
        )

        form = BallotForm(
            data={
                f"position_{self.position_one.pk}": self.candidate_one.pk,
                f"position_{self.position_two.pk}": self.candidate_three.pk,
            },
            election=self.election,
        )
        self.assertTrue(form.is_valid())

        with self.assertRaises(ValidationError):
            form.save(self.voter)
