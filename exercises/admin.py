from django.contrib import admin

from .models import Exercise


@admin.register(Exercise)
class ExerciseAdmin(admin.ModelAdmin):
    list_display = ("title", "body_part", "difficulty", "is_active", "created_by")
    list_filter = ("body_part", "difficulty", "is_active")
    search_fields = ("title", "description")
