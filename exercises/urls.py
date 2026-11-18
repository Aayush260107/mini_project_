from django.urls import path

from . import views

urlpatterns = [
    path("", views.exercise_list, name="exercise_list"),
    path("new/", views.exercise_create, name="exercise_create"),
    path("<int:pk>/", views.exercise_detail, name="exercise_detail"),
    path("<int:pk>/edit/", views.exercise_update, name="exercise_update"),
    path("<int:pk>/toggle/", views.exercise_toggle_active, name="exercise_toggle_active"),
]
