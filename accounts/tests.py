from django.test import TestCase
from django.urls import reverse

from .models import User


class RegistrationTests(TestCase):
    def test_voter_registration_creates_unverified_user(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "first_name": "Laksh",
                "last_name": "Sharma",
                "username": "laksh",
                "email": "laksh@example.com",
                "voter_id": "VOTER-500",
                "department": "IT",
                "phone_number": "9999999999",
                "password1": "StrongPass@123",
                "password2": "StrongPass@123",
            },
        )

        self.assertRedirects(response, reverse("accounts:login"))
        user = User.objects.get(username="laksh")
        self.assertEqual(user.role, User.Role.VOTER)
        self.assertFalse(user.is_verified)

    def test_registration_rejects_duplicate_username_email_and_voter_id(self):
        User.objects.create_user(
            username="laksh",
            email="laksh@example.com",
            voter_id="VOTER-500",
            password="StrongPass@123",
        )

        response = self.client.post(
            reverse("accounts:register"),
            {
                "first_name": "Laksh",
                "last_name": "Sharma",
                "username": "Laksh",
                "email": "LAKSH@EXAMPLE.COM",
                "voter_id": "voter-500",
                "department": "IT",
                "phone_number": "9999999999",
                "password1": "StrongPass@123",
                "password2": "StrongPass@123",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This username is already registered.")
        self.assertContains(response, "This email address is already registered.")
        self.assertContains(response, "This voter ID is already registered.")
        self.assertEqual(User.objects.count(), 1)


class AdminVoterReviewTests(TestCase):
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
            first_name="Riya",
            last_name="Singh",
            email="riya@example.com",
            voter_id="VOTER-101",
            department="Computer Science",
            phone_number="9876543210",
            password="Vote@12345",
            is_verified=False,
        )

    def test_admin_can_view_full_voter_details_before_verification(self):
        self.client.login(username="admin", password="Admin@12345")
        response = self.client.get(reverse("accounts:voter_detail", kwargs={"pk": self.voter.pk}))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "riya@example.com")
        self.assertContains(response, "9876543210")
        self.assertContains(response, "VOTER-101")
