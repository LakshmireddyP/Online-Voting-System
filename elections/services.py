from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import AuditLog, Candidate, CandidateApplication


def record_audit(action, summary, actor=None, target_type="", target_id="", metadata=None):
    AuditLog.objects.create(
        actor=actor,
        action=action,
        target_type=target_type,
        target_id=target_id,
        summary=summary,
        metadata=metadata or {},
    )


def approve_candidate_application(application, reviewer):
    if application.status != CandidateApplication.Status.PENDING:
        raise ValidationError("Only pending applications can be approved.")
    if not application.election.accepts_candidate_applications:
        raise ValidationError("Candidate nominations are already closed for this election.")
    if Candidate.objects.filter(
        position=application.position,
        full_name=application.display_name,
    ).exists():
        raise ValidationError("A candidate with this name already exists for the selected position.")

    with transaction.atomic():
        candidate = Candidate.objects.create(
            position=application.position,
            full_name=application.display_name,
            short_bio=application.short_bio,
            manifesto=application.manifesto,
            photo_url=application.photo_url,
        )
        application.status = CandidateApplication.Status.APPROVED
        application.reviewed_by = reviewer
        application.reviewed_at = timezone.now()
        application.approved_candidate = candidate
        application.save(
            update_fields=[
                "status",
                "reviewed_by",
                "reviewed_at",
                "approved_candidate",
                "updated_at",
            ]
        )
    return candidate


def reject_candidate_application(application, reviewer):
    if application.status != CandidateApplication.Status.PENDING:
        raise ValidationError("Only pending applications can be rejected.")

    application.status = CandidateApplication.Status.REJECTED
    application.reviewed_by = reviewer
    application.reviewed_at = timezone.now()
    application.save(
        update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"]
    )
