from django.urls import path
from . import views
from .views import upload_file, file_list, delete_file

urlpatterns = [
    path('', views.home, name='home'),
    path("profile/", views.profile, name="profile"),
    path("my-schedule/", views.my_schedule, name="my_schedule"),
    path("leagues/", views.league_list, name="league_list"),
    path("leagues/<int:league_id>/teams/", views.league_teams, name="league_teams"),
    path("teams/<int:team_id>/join/", views.team_join, name="team_join"),
    path("apply/", views.apply_page, name="apply"),
    path("dashboard/", views.president_dashboard, name="dashboard"),
    path("messages/", views.conversation_list, name="conversation_list"),
    path("messages/new/", views.conversation_create, name="conversation_create"),
    path("messages/<int:pk>/", views.conversation_detail, name="conversation_detail"),
    path("upload/", upload_file, name="upload"),
    path("files/", file_list, name="file_list"),
    path("files/delete/<int:pk>/", delete_file, name="delete_file"),
    path("user-admin/", views.user_admin_dashboard, name="user_admin_dashboard"),
    path("user-admin/<int:user_id>/change-role/", views.change_user_role, name="change_user_role"),
]