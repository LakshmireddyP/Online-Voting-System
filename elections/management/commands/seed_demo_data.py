from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from elections.models import Candidate, Election, Position


class Command(BaseCommand):
    help = "Create demo admin, voter, and sample election data."

    def handle(self, *args, **options):
        admin_defaults = {
            "email": "admin@example.com",
            "voter_id": "ADMIN-001",
            "first_name": "System",
            "last_name": "Admin",
            "is_staff": True,
            "is_superuser": True,
            "role": User.Role.ADMIN,
            "is_verified": True,
        }
        admin, created = User.objects.get_or_create(username="admin", defaults=admin_defaults)
        if created:
            admin.set_password("Admin@12345")
            admin.save()
            self.stdout.write(self.style.SUCCESS("Created admin user: admin / Admin@12345"))
        else:
            self.stdout.write("Admin user already exists.")

        for index in range(1, 4):
            username = f"voter{index}"
            voter, voter_created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": f"{username}@example.com",
                    "voter_id": f"VOTER-10{index}",
                    "first_name": f"Voter{index}",
                    "last_name": "Demo",
                    "department": "Computer Science",
                    "phone_number": f"90000000{index}",
                    "is_verified": True,
                },
            )
            if voter_created:
                voter.set_password("Vote@12345")
                voter.save()

        now = timezone.now()
        election, _ = Election.objects.get_or_create(
            title="Student Council General Election",
            defaults={
                "description": "Campus-wide election for student council leadership positions.",
                "start_time": now - timedelta(hours=2),
                "end_time": now + timedelta(days=1),
                "is_published": True,
                "allow_live_results": False,
                "created_by": admin,
            },
        )

        president, _ = Position.objects.get_or_create(
            election=election,
            title="President",
            defaults={"description": "Select the next student council president.", "display_order": 1},
        )
        secretary, _ = Position.objects.get_or_create(
            election=election,
            title="Secretary",
            defaults={"description": "Select the next student council secretary.", "display_order": 2},
        )

        for position, names in {
            president: ["Aarav Mehta", "Sara Iqbal"],
            secretary: ["Neha Das", "Karan Patel"],
        }.items():
            for name in names:
                Candidate.objects.get_or_create(
                    position=position,
                    full_name=name,
                    defaults={
                        "short_bio": f"{name} is contesting for {position.title}.",
                        "manifesto": "Focus on transparency, representation, and timely execution.",
                    },
                )

        Election.objects.get_or_create(
            title="Department Representative Election",
            defaults={
                "description": "Election for department representatives scheduled for next week.",
                "start_time": now + timedelta(days=7),
                "end_time": now + timedelta(days=8),
                "is_published": True,
                "created_by": admin,
            },
        )

        self.stdout.write(self.style.SUCCESS("Demo data is ready."))
