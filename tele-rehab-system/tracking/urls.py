from django.urls import path

from . import views

urlpatterns = [
    path("", views.my_progress, name="my_progress"),
    path("log/<int:item_id>/", views.log_exercise, name="log_exercise"),
]
