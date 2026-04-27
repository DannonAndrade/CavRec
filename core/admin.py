from django.contrib import admin
from .models import (
    UserProfile,
    Conversation,
    Message,
    League,
    Team,
    TeamMembership,
    TeamJoinRequest,
    Game,
)


class TeamMembershipInline(admin.TabularInline):
    model = TeamMembership
    extra = 1


@admin.register(League)
class LeagueAdmin(admin.ModelAdmin):
    list_display = ["id", "name"]


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "league", "is_private"]
    list_filter = ["league", "is_private"]
    inlines = [TeamMembershipInline]


@admin.register(TeamJoinRequest)
class TeamJoinRequestAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "team", "status", "requested_at"]
    list_filter = ["status", "team__league"]
    search_fields = ["user__username"]


@admin.register(Game)
class GameAdmin(admin.ModelAdmin):
    list_display = ["id", "start_at", "location", "home_team", "away_team", "status"]
    list_filter = ["status", "home_team__league"]


@admin.register(TeamMembership)
class TeamMembershipAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "league", "team", "joined_at"]
    list_filter = ["league", "team__league"]
    search_fields = ["user__username"]


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ['id', 'created_at', 'updated_at']
    filter_horizontal = ['participants']


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ['id', 'conversation', 'sender', 'sent_at', 'body_preview']

    def body_preview(self, obj):
        return obj.body[:50] + '...' if len(obj.body) > 50 else obj.body
    body_preview.short_description = 'Body'

admin.site.register(UserProfile)