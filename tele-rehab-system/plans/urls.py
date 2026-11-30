from django.urls import path

from . import views

urlpatterns = [
    path("", views.plan_list, name="plan_list"),
    path("new/", views.plan_create, name="plan_create"),
    path("<int:pk>/", views.plan_detail, name="plan_detail"),
    path("<int:pk>/edit/", views.plan_edit, name="plan_edit"),
    path("<int:pk>/toggle/", views.plan_toggle_active, name="plan_toggle_active"),
    path("<int:pk>/delete/", views.plan_delete, name="plan_delete"),
]
