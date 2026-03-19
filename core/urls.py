from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path("profile/", views.profile, name="profile"),
    path("apply/", views.apply_page, name="apply"),
    path("dashboard/", views.president_dashboard, name="dashboard"),
    path("messages/", views.conversation_list, name="conversation_list"),
    path("messages/new/", views.conversation_create, name="conversation_create"),
    path("messages/<int:pk>/", views.conversation_detail, name="conversation_detail"),
]