from django.contrib import admin

from .models import Exercise


@admin.register(Exercise)
class ExerciseAdmin(admin.ModelAdmin):
    list_display = ("name", "body_area", "difficulty")
    list_filter = ("body_area", "difficulty")
    search_fields = ("name",)
