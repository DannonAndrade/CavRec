from django.urls import path
from . import views
from .views import upload_file, file_list, delete_file

urlpatterns = [
    path('', views.home, name='home'),
    path("profile/", views.profile, name="profile"),
    path("my-schedule/", views.my_schedule, name="my_schedule"),
    path("leagues/", views.league_list, name="league_list"),
    path("leagues/<int:league_id>/teams/", views.league_teams, name="league_teams"),
    path("leagues/<int:league_id>/teams/new/", views.team_create, name="team_create"),
    path("teams/<int:team_id>/", views.team_detail, name="team_detail"),
    path("teams/<int:team_id>/edit/", views.team_edit, name="team_edit"),
    path("teams/<int:team_id>/delete/", views.team_delete, name="team_delete"),
    path("teams/<int:team_id>/join/", views.team_join, name="team_join"),
    path("teams/requests/<int:request_id>/action/", views.team_request_action, name="team_request_action"),
    path("apply/", views.apply_page, name="apply"),
    path("dashboard/", views.president_dashboard, name="dashboard"),
    path("schedule/master/", views.master_schedule, name="master_schedule"),
    path("games/manage/", views.game_manage, name="game_manage"),
    path("games/new/", views.game_create, name="game_create"),
    path("games/<int:game_id>/edit/", views.game_edit, name="game_edit"),
    path("games/<int:game_id>/delete/", views.game_delete, name="game_delete"),
    path("messages/", views.conversation_list, name="conversation_list"),
    path("messages/new/", views.conversation_create, name="conversation_create"),
    path("messages/<int:pk>/", views.conversation_detail, name="conversation_detail"),
    path("upload/", upload_file, name="upload"),
    path("files/", file_list, name="file_list"),
    path("files/delete/<int:pk>/", delete_file, name="delete_file"),
    path("user-admin/", views.user_admin_dashboard, name="user_admin_dashboard"),
    path("user-admin/<int:user_id>/change-role/", views.change_user_role, name="change_user_role"),
]