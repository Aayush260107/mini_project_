from django.contrib import admin

from .models import Plan, PlanExercise


class PlanExerciseInline(admin.TabularInline):
    model = PlanExercise
    extra = 1


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("title", "patient", "therapist", "start_date", "end_date", "is_active")
    inlines = [PlanExerciseInline]
