from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, FormView, ListView, TemplateView, UpdateView, DeleteView

from accounts.models import User

from .forms import (
    BallotForm,
    CandidateApplicationForm,
    CandidateForm,
    ElectionForm,
    PositionForm,
)
from .models import AuditLog, Candidate, CandidateApplication, Election, Position
from .services import (
    approve_candidate_application,
    record_audit,
    reject_candidate_application,
)


class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff


class HomeView(TemplateView):
    template_name = "elections/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        published = list(Election.objects.published_with_related())
        context["open_elections"] = [election for election in published if election.is_open][:4]
        context["upcoming_elections"] = [
            election for election in published if not election.has_started
        ][:4]
        context["closed_elections"] = [
            election for election in published if election.has_ended
        ][:4]
        return context


class ElectionListView(LoginRequiredMixin, ListView):
    template_name = "elections/election_list.html"
    context_object_name = "elections"

    def get_queryset(self):
        if self.request.user.is_staff:
            return Election.objects.with_related()
        return Election.objects.published_with_related()


class ElectionDetailView(LoginRequiredMixin, DetailView):
    template_name = "elections/election_detail.html"
    context_object_name = "election"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        if self.request.user.is_staff:
            return Election.objects.with_related()
        return Election.objects.published_with_related()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        election = self.object
        context["user_has_voted"] = election.has_voter_voted(self.request.user)
        context["can_vote"] = (
            self.request.user.role == User.Role.VOTER
            and self.request.user.is_verified
            and not self.request.user.is_staff
            and election.is_open
            and not context["user_has_voted"]
        )
        context["can_view_results"] = election.can_view_results(self.request.user)
        return context


class CastBallotView(LoginRequiredMixin, FormView):
    template_name = "elections/ballot.html"
    form_class = BallotForm

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.election = get_object_or_404(Election.objects.published_with_related(), slug=kwargs["slug"])
        if request.user.role != User.Role.VOTER or request.user.is_staff:
            messages.error(request, "Only voter accounts can cast ballots.")
            return redirect("accounts:dashboard")
        if not request.user.is_verified:
            messages.error(request, "Your account is not verified for voting yet.")
            return redirect("accounts:dashboard")
        if not self.election.is_open:
            messages.error(request, "This election is not open for voting.")
            return redirect("elections:detail", slug=self.election.slug)
        if self.election.has_voter_voted(request.user):
            messages.warning(request, "You have already submitted your ballot for this election.")
            return redirect("elections:detail", slug=self.election.slug)
        if not self.election.positions.exists():
            messages.error(request, "This election has no positions configured yet.")
            return redirect("elections:detail", slug=self.election.slug)
        if any(position.candidates.count() == 0 for position in self.election.positions.all()):
            messages.error(request, "Some positions do not have candidates yet, so the ballot is unavailable.")
            return redirect("elections:detail", slug=self.election.slug)
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["election"] = self.election
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["election"] = self.election
        return context

    def form_valid(self, form):
        try:
            form.save(self.request.user)
        except ValidationError as exc:
            form.add_error(None, exc)
            return self.form_invalid(form)

        record_audit(
            action="ballot_cast",
            summary=f"{self.request.user.full_name} submitted a ballot in {self.election.title}.",
            actor=self.request.user,
            target_type="election",
            target_id=str(self.election.pk),
        )
        messages.success(self.request, "Ballot submitted successfully.")
        return redirect("accounts:dashboard")


class CandidateApplicationCreateView(LoginRequiredMixin, CreateView):
    model = CandidateApplication
    form_class = CandidateApplicationForm
    template_name = "elections/candidate_application_form.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.election = get_object_or_404(
            Election.objects.published_with_related(),
            slug=kwargs["slug"],
        )
        self.available_positions = self.election.positions.exclude(
            candidate_applications__applicant=request.user
        )
        if request.user.is_staff:
            messages.warning(
                request,
                "Administrators manage candidates directly and cannot use candidate self-registration.",
            )
            return redirect("elections:detail", slug=self.election.slug)
        if request.user.role != User.Role.CANDIDATE:
            messages.warning(
                request,
                "Only candidate accounts can submit nomination forms. Register a candidate account if you need contestant access.",
            )
            return redirect("elections:detail", slug=self.election.slug)
        if not request.user.is_verified:
            messages.error(
                request,
                "Your candidate account must be verified before you can apply for ballot positions.",
            )
            return redirect("accounts:dashboard")
        if not self.election.accepts_candidate_applications:
            messages.error(request, "Candidate nominations are closed for this election.")
            return redirect("elections:detail", slug=self.election.slug)
        if not self.available_positions.exists():
            messages.warning(
                request,
                "You already have candidate applications for every available position in this election.",
            )
            return redirect("elections:detail", slug=self.election.slug)
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        kwargs["election"] = self.election
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["election"] = self.election
        return context

    def form_valid(self, form):
        self.object = form.save(self.request.user, self.election)
        record_audit(
            action="candidate_application_submitted",
            summary=f"{self.request.user.full_name} applied for {self.object.position.title} in {self.election.title}.",
            actor=self.request.user,
            target_type="candidate_application",
            target_id=str(self.object.pk),
        )
        messages.success(
            self.request,
            "Candidate application submitted. An administrator must approve it before you appear on the ballot.",
        )
        return redirect("elections:detail", slug=self.election.slug)


class ElectionResultView(LoginRequiredMixin, DetailView):
    template_name = "elections/results.html"
    context_object_name = "election"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        if self.request.user.is_staff:
            return Election.objects.with_related()
        return Election.objects.published_with_related()

    def get_object(self, queryset=None):
        election = super().get_object(queryset)
        if not election.can_view_results(self.request.user):
            messages.warning(self.request, "Results are not available yet.")
            raise PermissionDenied
        return election

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        results = []
        for position in self.object.positions.prefetch_related("candidates"):
            candidates = list(position.candidates.annotate(total_votes=Count("votes")))
            total_votes = sum(candidate.total_votes for candidate in candidates)
            rows = []
            for candidate in candidates:
                percentage = 0
                if total_votes:
                    percentage = round((candidate.total_votes / total_votes) * 100, 1)
                rows.append(
                    {
                        "candidate": candidate,
                        "votes": candidate.total_votes,
                        "percentage": percentage,
                    }
                )
            results.append({"position": position, "rows": rows, "total_votes": total_votes})
        context["results"] = results
        return context


class ManagementListView(StaffRequiredMixin, ListView):
    template_name = "elections/manage_list.html"
    context_object_name = "elections"
    queryset = Election.objects.with_related()


class AuditLogListView(StaffRequiredMixin, ListView):
    template_name = "elections/audit_log.html"
    context_object_name = "logs"
    queryset = AuditLog.objects.select_related("actor")


class CandidateApplicationListView(StaffRequiredMixin, ListView):
    template_name = "elections/candidate_application_list.html"
    context_object_name = "applications"
    queryset = CandidateApplication.objects.select_related(
        "applicant",
        "election",
        "position",
        "reviewed_by",
        "approved_candidate",
    )


class ElectionCreateView(StaffRequiredMixin, CreateView):
    model = Election
    form_class = ElectionForm
    template_name = "elections/form.html"

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        record_audit(
            action="election_created",
            summary=f"Election {self.object.title} was created.",
            actor=self.request.user,
            target_type="election",
            target_id=str(self.object.pk),
        )
        messages.success(self.request, "Election created.")
        return response

    def get_success_url(self):
        return reverse("elections:manage")


class ElectionUpdateView(StaffRequiredMixin, UpdateView):
    model = Election
    form_class = ElectionForm
    template_name = "elections/form.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def form_valid(self, form):
        response = super().form_valid(form)
        record_audit(
            action="election_updated",
            summary=f"Election {self.object.title} was updated.",
            actor=self.request.user,
            target_type="election",
            target_id=str(self.object.pk),
        )
        messages.success(self.request, "Election updated.")
        return response

    def get_success_url(self):
        return reverse("elections:manage")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["positions"] = self.object.positions.all()
        return context


class ElectionDeleteView(StaffRequiredMixin, DeleteView):
    model = Election
    slug_field = "slug"
    slug_url_kwarg = "slug"
    success_url = reverse_lazy("elections:manage")

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        title = self.object.title
        pk = self.object.pk
        response = super().delete(request, *args, **kwargs)
        record_audit(
            action="election_deleted",
            summary=f"Election {title} was deleted.",
            actor=self.request.user,
            target_type="election",
            target_id=str(pk),
        )
        messages.success(self.request, "Election deleted.")
        return response


class PositionCreateView(StaffRequiredMixin, CreateView):
    model = Position
    form_class = PositionForm
    template_name = "elections/form.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_staff:
            return self.handle_no_permission()
        self.election = get_object_or_404(Election, slug=kwargs["slug"])
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.election = self.election
        response = super().form_valid(form)
        record_audit(
            action="position_created",
            summary=f"Position {self.object.title} was added to {self.election.title}.",
            actor=self.request.user,
            target_type="position",
            target_id=str(self.object.pk),
        )
        messages.success(self.request, "Position added.")
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["parent_election"] = self.election
        return context

    def get_success_url(self):
        return reverse("elections:edit", kwargs={"slug": self.election.slug})


class PositionUpdateView(StaffRequiredMixin, UpdateView):
    model = Position
    form_class = PositionForm
    template_name = "elections/form.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        record_audit(
            action="position_updated",
            summary=f"Position {self.object.title} was updated.",
            actor=self.request.user,
            target_type="position",
            target_id=str(self.object.pk),
        )
        messages.success(self.request, "Position updated.")
        return response

    def get_success_url(self):
        return reverse("elections:edit", kwargs={"slug": self.object.election.slug})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["candidates"] = self.object.candidates.all()
        return context


class CandidateCreateView(StaffRequiredMixin, CreateView):
    model = Candidate
    form_class = CandidateForm
    template_name = "elections/form.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_staff:
            return self.handle_no_permission()
        self.position = get_object_or_404(Position, pk=kwargs["position_id"])
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.position = self.position
        response = super().form_valid(form)
        record_audit(
            action="candidate_created",
            summary=f"Candidate {self.object.full_name} was added to {self.position.title}.",
            actor=self.request.user,
            target_type="candidate",
            target_id=str(self.object.pk),
        )
        messages.success(self.request, "Candidate added.")
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["parent_position"] = self.position
        return context

    def get_success_url(self):
        return reverse("elections:position_edit", kwargs={"pk": self.position.pk})


class CandidateUpdateView(StaffRequiredMixin, UpdateView):
    model = Candidate
    form_class = CandidateForm
    template_name = "elections/form.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        record_audit(
            action="candidate_updated",
            summary=f"Candidate {self.object.full_name} was updated.",
            actor=self.request.user,
            target_type="candidate",
            target_id=str(self.object.pk),
        )
        messages.success(self.request, "Candidate updated.")
        return response

    def get_success_url(self):
        return reverse("elections:position_edit", kwargs={"pk": self.object.position.pk})


@require_POST
def approve_candidate_application_view(request, pk):
    if not request.user.is_authenticated or not request.user.is_staff:
        return redirect("accounts:login")

    application = get_object_or_404(
        CandidateApplication.objects.select_related(
            "applicant",
            "election",
            "position",
        ),
        pk=pk,
    )
    try:
        candidate = approve_candidate_application(application, request.user)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        record_audit(
            action="candidate_application_approved",
            summary=f"{application.display_name} was approved for {application.position.title} in {application.election.title}.",
            actor=request.user,
            target_type="candidate_application",
            target_id=str(application.pk),
            metadata={"candidate_id": candidate.pk},
        )
        messages.success(request, f"{application.display_name} is now on the ballot.")
    return redirect("elections:candidate_applications")


@require_POST
def reject_candidate_application_view(request, pk):
    if not request.user.is_authenticated or not request.user.is_staff:
        return redirect("accounts:login")

    application = get_object_or_404(
        CandidateApplication.objects.select_related(
            "applicant",
            "election",
            "position",
        ),
        pk=pk,
    )
    try:
        reject_candidate_application(application, request.user)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        record_audit(
            action="candidate_application_rejected",
            summary=f"{application.display_name} was rejected for {application.position.title} in {application.election.title}.",
            actor=request.user,
            target_type="candidate_application",
            target_id=str(application.pk),
        )
        messages.success(request, f"{application.display_name}'s application was rejected.")
    return redirect("elections:candidate_applications")
