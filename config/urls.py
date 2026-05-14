from django.contrib import admin
from django.urls import include, path

from elections.views import HomeView

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("", HomeView.as_view(), name="home"),
    path("accounts/", include("accounts.urls")),
    path("elections/", include("elections.urls")),
]
