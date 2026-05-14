from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    REQUIRED_FIELDS = ["email", "voter_id"]

    class Role(models.TextChoices):
        ADMIN = "admin", "Administrator"
        VOTER = "voter", "Voter"
        CANDIDATE = "candidate", "Candidate"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.VOTER)
    email = models.EmailField(unique=True)
    voter_id = models.CharField(max_length=30, unique=True)
    department = models.CharField(max_length=120, blank=True)
    phone_number = models.CharField(max_length=20, blank=True)
    is_verified = models.BooleanField(default=False)

    class Meta:
        ordering = ["first_name", "last_name", "username"]

    def save(self, *args, **kwargs):
        if self.is_staff or self.is_superuser:
            self.role = self.Role.ADMIN
            self.is_verified = True
        super().save(*args, **kwargs)

    @property
    def full_name(self):
        return self.get_full_name() or self.username

    def __str__(self):
        return f"{self.full_name} ({self.voter_id})"
