from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class PetStopUserAdmin(UserAdmin):
    fieldsets = (*UserAdmin.fieldsets, ("TruePack profile", {"fields": ("city",)}))
    add_fieldsets = (
        *UserAdmin.add_fieldsets,
        ("TruePack profile", {"fields": ("email", "first_name", "last_name", "city")}),
    )
