from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView

from elections.models import AuditLog, Election, Vote
from elections.services import record_audit

from .forms import ProfileUpdateForm, VoterRegistrationForm
from .models import User


class RegisterView(CreateView):
    form_class = VoterRegistrationForm
    template_name = "accounts/register.html"
    success_url = reverse_lazy("accounts:login")

    def form_valid(self, form):
        response = super().form_valid(form)
        record_audit(
            action="user_registered",
            summary=f"New voter registration submitted for {self.object.full_name}.",
            actor=self.object,
            target_type="user",
            target_id=str(self.object.pk),
        )
        messages.success(
            self.request,
            "Registration submitted. An administrator must verify your voter account before you can vote.",
        )
        return response


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "accounts/dashboard.html"

    def get_template_names(self):
        if self.request.user.is_staff:
            return ["accounts/admin_dashboard.html"]
        return [self.template_name]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.user.is_staff:
            context.update(
                {
                    "election_count": Election.objects.count(),
                    "open_election_count": sum(
                        1 for election in Election.objects.all() if election.is_open
                    ),
                    "registered_voters": User.objects.filter(
                        role=User.Role.VOTER
                    ).count(),
                    "pending_voters": User.objects.filter(
                        role=User.Role.VOTER,
                        is_verified=False,
                    )[:8],
                    "recent_logs": AuditLog.objects.select_related("actor")[:12],
                    "recent_elections": Election.objects.order_by("-created_at")[:6],
                }
            )
            return context

        published_elections = list(Election.objects.published_with_related())
        active_elections = [
            election for election in published_elections if election.is_open
        ]
        upcoming_elections = [
            election for election in published_elections if not election.has_started
        ]
        past_elections = [
            election for election in published_elections if election.has_ended
        ][:5]
        vote_history = Vote.objects.filter(voter=self.request.user).select_related(
            "election",
            "position",
            "candidate",
        )
        context.update(
            {
                "active_elections": active_elections,
                "upcoming_elections": upcoming_elections[:5],
                "past_elections": past_elections,
                "vote_history": vote_history,
            }
        )
        return context


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    form_class = ProfileUpdateForm
    template_name = "accounts/profile.html"
    success_url = reverse_lazy("accounts:profile")

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        messages.success(self.request, "Profile updated.")
        return super().form_valid(form)


class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff


class VoterListView(StaffRequiredMixin, ListView):
    model = User
    template_name = "accounts/voter_list.html"
    context_object_name = "voters"

    def get_queryset(self):
        return User.objects.filter(role=User.Role.VOTER).order_by("is_verified", "username")


class VoterDetailView(StaffRequiredMixin, DetailView):
    model = User
    template_name = "accounts/voter_detail.html"
    context_object_name = "voter"

    def get_queryset(self):
        return User.objects.filter(role=User.Role.VOTER)


@require_POST
def toggle_voter_verification(request, pk):
    if not request.user.is_authenticated or not request.user.is_staff:
        return redirect("accounts:login")

    voter = get_object_or_404(User, pk=pk, role=User.Role.VOTER)
    voter.is_verified = not voter.is_verified
    voter.save(update_fields=["is_verified"])
    state = "verified" if voter.is_verified else "marked as unverified"
    record_audit(
        action="voter_status_changed",
        summary=f"{voter.full_name} was {state}.",
        actor=request.user,
        target_type="user",
        target_id=str(voter.pk),
        metadata={"is_verified": voter.is_verified},
    )
    messages.success(request, f"{voter.full_name} is now {state}.")
    return redirect("accounts:voter_list")
