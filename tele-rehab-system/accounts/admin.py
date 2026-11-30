from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import PatientProfile, TherapistProfile, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "is_staff")
    list_filter = ("role", "is_staff", "is_active")
    fieldsets = UserAdmin.fieldsets + (("Role", {"fields": ("role",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Role", {"fields": ("role",)}),)


admin.site.register(PatientProfile)
admin.site.register(TherapistProfile)
