from django.contrib import admin

from .models import AuditLog, Candidate, CandidateApplication, Election, Position, Vote


class PositionInline(admin.TabularInline):
    model = Position
    extra = 1


@admin.register(Election)
class ElectionAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "start_time",
        "end_time",
        "is_published",
        "allow_live_results",
        "results_published",
    )
    list_filter = ("is_published", "allow_live_results", "results_published")
    search_fields = ("title", "description")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [PositionInline]


@admin.register(Position)
class PositionAdmin(admin.ModelAdmin):
    list_display = ("title", "election", "display_order")
    list_filter = ("election",)
    search_fields = ("title", "election__title")


@admin.register(Candidate)
class CandidateAdmin(admin.ModelAdmin):
    list_display = ("full_name", "position", "election_name")
    list_filter = ("position__election", "position")
    search_fields = ("full_name", "position__title", "position__election__title")

    @staticmethod
    def election_name(obj):
        return obj.position.election.title


@admin.register(CandidateApplication)
class CandidateApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "display_name",
        "position",
        "election_name",
        "applicant",
        "status",
        "created_at",
    )
    list_filter = ("status", "election", "position")
    search_fields = (
        "display_name",
        "applicant__username",
        "applicant__email",
        "position__title",
        "election__title",
    )

    @staticmethod
    def election_name(obj):
        return obj.election.title


@admin.register(Vote)
class VoteAdmin(admin.ModelAdmin):
    list_display = ("voter", "election", "position", "candidate", "created_at")
    list_filter = ("election", "position")
    search_fields = ("voter__username", "candidate__full_name")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("action", "summary", "actor", "created_at")
    list_filter = ("action",)
    search_fields = ("summary", "target_type", "target_id", "actor__username")
