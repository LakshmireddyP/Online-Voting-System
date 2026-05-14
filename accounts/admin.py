from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = (
        "username",
        "email",
        "role",
        "voter_id",
        "department",
        "is_verified",
        "is_staff",
    )
    list_filter = ("role", "is_verified", "is_staff", "is_superuser", "is_active")
    fieldsets = DjangoUserAdmin.fieldsets + (
        (
            "Voting Profile",
            {
                "fields": (
                    "role",
                    "voter_id",
                    "department",
                    "phone_number",
                    "is_verified",
                )
            },
        ),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        (
            "Voting Profile",
            {
                "fields": (
                    "email",
                    "voter_id",
                    "department",
                    "phone_number",
                    "role",
                    "is_verified",
                )
            },
        ),
    )
    search_fields = ("username", "email", "voter_id", "first_name", "last_name")
