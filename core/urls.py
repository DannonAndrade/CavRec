from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path("profile/", views.profile, name="profile"),
    path("apply/", views.apply_page, name="apply"),
    path("dashboard/", views.president_dashboard, name="dashboard"),
]