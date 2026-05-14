from django.contrib.auth import views as auth_views
from django.urls import path

from .views import (
    DashboardView,
    ProfileUpdateView,
    RegisterView,
    VoterDetailView,
    VoterListView,
    toggle_voter_verification,
)

app_name = "accounts"

urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(template_name="registration/login.html"),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("register/", RegisterView.as_view(), name="register"),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("profile/", ProfileUpdateView.as_view(), name="profile"),
    path("voters/", VoterListView.as_view(), name="voter_list"),
    path("voters/<int:pk>/", VoterDetailView.as_view(), name="voter_detail"),
    path(
        "voters/<int:pk>/toggle-verification/",
        toggle_voter_verification,
        name="toggle_verification",
    ),
]
