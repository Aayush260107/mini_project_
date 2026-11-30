from django.urls import path

from . import views

urlpatterns = [
    path("", views.exercise_list, name="exercise_list"),
    path("new/", views.exercise_create, name="exercise_create"),
    path("<int:pk>/", views.exercise_detail, name="exercise_detail"),
    path("<int:pk>/edit/", views.exercise_edit, name="exercise_edit"),
    path("<int:pk>/delete/", views.exercise_delete, name="exercise_delete"),
]
