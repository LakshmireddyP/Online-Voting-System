from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


def generate_unique_slug(model_class, value, instance_pk=None):
    base_slug = slugify(value)[:45] or "election"
    slug = base_slug
    counter = 2
    while model_class.objects.filter(slug=slug).exclude(pk=instance_pk).exists():
        suffix = f"-{counter}"
        slug = f"{base_slug[: 45 - len(suffix)]}{suffix}"
        counter += 1
    return slug


class ElectionQuerySet(models.QuerySet):
    def with_related(self):
        return self.prefetch_related("positions__candidates").select_related("created_by")

    def published(self):
        return self.filter(is_published=True)

    def published_with_related(self):
        return self.published().with_related()


class Election(models.Model):
    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, blank=True)
    description = models.TextField()
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    is_published = models.BooleanField(default=False)
    allow_live_results = models.BooleanField(default=False)
    results_published = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_elections",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ElectionQuerySet.as_manager()

    class Meta:
        ordering = ["-start_time", "title"]

    def clean(self):
        if self.end_time <= self.start_time:
            raise ValidationError("End time must be after the start time.")

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generate_unique_slug(Election, self.title, self.pk)
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def has_started(self):
        return timezone.now() >= self.start_time

    @property
    def has_ended(self):
        return timezone.now() >= self.end_time

    @property
    def is_open(self):
        return self.is_published and self.has_started and not self.has_ended

    @property
    def accepts_candidate_applications(self):
        return self.is_published and not self.has_started

    @property
    def status_label(self):
        if not self.is_published:
            return "Draft"
        if self.is_open:
            return "Open"
        if self.has_ended:
            return "Closed"
        return "Scheduled"

    def has_voter_voted(self, voter):
        if not voter.is_authenticated:
            return False
        return self.votes.filter(voter=voter).exists()

    def has_voter_completed(self, voter):
        if not voter.is_authenticated:
            return False
        position_count = self.positions.count()
        if position_count == 0:
            return False
        return self.votes.filter(voter=voter).count() == position_count

    def can_view_results(self, user):
        if user.is_staff:
            return True
        if self.allow_live_results:
            return self.is_published
        if self.results_published:
            return True
        return self.has_ended

    def __str__(self):
        return self.title


class Position(models.Model):
    election = models.ForeignKey(
        Election,
        on_delete=models.CASCADE,
        related_name="positions",
    )
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    display_order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["display_order", "title"]
        constraints = [
            models.UniqueConstraint(
                fields=["election", "title"],
                name="unique_position_per_election",
            )
        ]

    def __str__(self):
        return f"{self.title} - {self.election.title}"


class Candidate(models.Model):
    position = models.ForeignKey(
        Position,
        on_delete=models.CASCADE,
        related_name="candidates",
    )
    full_name = models.CharField(max_length=150)
    short_bio = models.TextField(blank=True)
    manifesto = models.TextField(blank=True)
    photo_url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["full_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["position", "full_name"],
                name="unique_candidate_per_position",
            )
        ]

    @property
    def election(self):
        return self.position.election

    def __str__(self):
        return f"{self.full_name} ({self.position.title})"


class CandidateApplication(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="candidate_applications",
    )
    election = models.ForeignKey(
        Election,
        on_delete=models.CASCADE,
        related_name="candidate_applications",
    )
    position = models.ForeignKey(
        Position,
        on_delete=models.CASCADE,
        related_name="candidate_applications",
    )
    display_name = models.CharField(max_length=150)
    short_bio = models.TextField()
    manifesto = models.TextField(blank=True)
    photo_url = models.URLField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_candidate_applications",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    approved_candidate = models.OneToOneField(
        Candidate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="source_application",
    )
    admin_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["status", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["applicant", "position"],
                name="one_candidate_application_per_position_per_user",
            )
        ]

    def clean(self):
        if not self.position_id or not self.election_id or not self.applicant_id:
            return
        if self.position.election_id != self.election_id:
            raise ValidationError("Selected position does not belong to this election.")
        if self.applicant.role != self.applicant.Role.CANDIDATE:
            raise ValidationError("Only registered candidate accounts can apply for ballot positions.")
        if not self.applicant.is_verified:
            raise ValidationError("Only verified candidate accounts can apply for ballot positions.")
        if not self.election.accepts_candidate_applications:
            raise ValidationError("Candidate nominations are closed for this election.")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.display_name} application for {self.position.title}"


class Vote(models.Model):
    election = models.ForeignKey(
        Election,
        on_delete=models.CASCADE,
        related_name="votes",
    )
    position = models.ForeignKey(
        Position,
        on_delete=models.CASCADE,
        related_name="votes",
    )
    candidate = models.ForeignKey(
        Candidate,
        on_delete=models.CASCADE,
        related_name="votes",
    )
    voter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="votes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["election", "position", "voter"],
                name="one_vote_per_position_per_voter",
            )
        ]

    def clean(self):
        if self.position.election_id != self.election_id:
            raise ValidationError("Selected position does not belong to this election.")
        if self.candidate.position_id != self.position_id:
            raise ValidationError("Selected candidate does not belong to this position.")
        if not self.election.is_open:
            raise ValidationError("Voting is currently closed for this election.")
        if self.voter.role != self.voter.Role.VOTER:
            raise ValidationError("Only voter accounts can cast ballots.")
        if not self.voter.is_verified:
            raise ValidationError("Only verified voters can cast ballots.")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.voter.full_name} -> {self.candidate.full_name}"


class AuditLog(models.Model):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=100)
    target_type = models.CharField(max_length=100, blank=True)
    target_id = models.CharField(max_length=100, blank=True)
    summary = models.CharField(max_length=255)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} at {self.created_at:%Y-%m-%d %H:%M}"
