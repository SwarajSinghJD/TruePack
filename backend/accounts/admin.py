from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class PetStopUserAdmin(UserAdmin):
    fieldsets = (*UserAdmin.fieldsets, ("PetStop profile", {"fields": ("city",)}))
    add_fieldsets = (
        *UserAdmin.add_fieldsets,
        ("PetStop profile", {"fields": ("email", "first_name", "last_name", "city")}),
    )
