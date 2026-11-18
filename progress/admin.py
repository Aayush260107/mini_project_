from django.contrib import admin

from .models import ProgressLog


@admin.register(ProgressLog)
class ProgressLogAdmin(admin.ModelAdmin):
    list_display = ("plan_exercise", "log_date", "completed", "pain_level")
    list_filter = ("completed", "log_date")
    date_hierarchy = "log_date"
