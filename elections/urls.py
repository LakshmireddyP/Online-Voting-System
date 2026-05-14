from django.urls import path

from .views import (
    AuditLogListView,
    CandidateCreateView,
    CandidateUpdateView,
    CastBallotView,
    ElectionCreateView,
    ElectionDeleteView,
    ElectionDetailView,
    ElectionListView,
    ElectionResultView,
    ElectionUpdateView,
    ManagementListView,
    PositionCreateView,
    PositionUpdateView,
)

app_name = "elections"

urlpatterns = [
    path("", ElectionListView.as_view(), name="list"),
    path("manage/", ManagementListView.as_view(), name="manage"),
    path("manage/audit/", AuditLogListView.as_view(), name="audit"),
    path("manage/create/", ElectionCreateView.as_view(), name="create"),
    path("manage/<slug:slug>/edit/", ElectionUpdateView.as_view(), name="edit"),
    path("manage/<slug:slug>/delete/", ElectionDeleteView.as_view(), name="delete"),
    path("manage/<slug:slug>/positions/add/", PositionCreateView.as_view(), name="position_add"),
    path("manage/positions/<int:pk>/edit/", PositionUpdateView.as_view(), name="position_edit"),
    path(
        "manage/positions/<int:position_id>/candidates/add/",
        CandidateCreateView.as_view(),
        name="candidate_add",
    ),
    path("manage/candidates/<int:pk>/edit/", CandidateUpdateView.as_view(), name="candidate_edit"),
    path("<slug:slug>/ballot/", CastBallotView.as_view(), name="ballot"),
    path("<slug:slug>/results/", ElectionResultView.as_view(), name="results"),
    path("<slug:slug>/", ElectionDetailView.as_view(), name="detail"),
]
