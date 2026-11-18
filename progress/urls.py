from django.urls import path

from . import views

urlpatterns = [
    # patient
    path("today/", views.today_plan, name="today_plan"),
    path("log/<int:item_id>/", views.log_exercise, name="log_exercise"),
    path("me/", views.my_progress, name="my_progress"),
    # therapist
    path("patients/", views.patient_list, name="patient_list"),
    path("patients/<int:patient_id>/", views.patient_progress, name="patient_progress"),
]
