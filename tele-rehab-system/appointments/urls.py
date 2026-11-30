from django.urls import path

from . import views

urlpatterns = [
    path("", views.appointment_list, name="appointment_list"),
    path("new/", views.appointment_request, name="appointment_request"),
    path("<int:pk>/confirm/", views.appointment_confirm, name="appointment_confirm"),
    path("<int:pk>/complete/", views.appointment_complete, name="appointment_complete"),
    path("<int:pk>/cancel/", views.appointment_cancel, name="appointment_cancel"),
]
