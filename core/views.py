import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction
from django.db.models import Q, Count
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import UploadForm, AvatarForm, ChangeUserRoleForm, TeamForm, GameForm, ProfileInfoForm, LeagueForm, TeamRecordForm
from .models import UploadedFile, UserProfile

from .models import Conversation, Message, Game, TeamMembership, League, Team, TeamJoinRequest
from .forms import MessageForm, StartConversationForm

User = get_user_model()


def is_user_admin(user):
    return hasattr(user, "profile") and user.profile.role == "admin"


def not_user_admin(user):
    """Allows access only to users who are NOT User Administrators."""
    return not is_user_admin(user)


def is_officer(user):
    return hasattr(user, "profile") and user.profile.role == "officer"


def is_team_captain(user, team):
    """Return True if the user is the captain of the given team."""
    return TeamMembership.objects.filter(user=user, team=team, is_captain=True).exists()


def can_manage_team(user, team):
    """Return True if the user is an officer or the team captain."""
    return is_officer(user) or is_team_captain(user, team)


@login_required
@user_passes_test(is_officer, login_url='/')
def upload_file(request):
    if request.method == 'POST':
        form = UploadForm(request.POST, request.FILES)
        if form.is_valid():
            doc = form.save(commit=False)
            doc.uploaded_by = request.user
            doc.save()
            return redirect('file_list')
    else:
        form = UploadForm()
    return render(request, 'upload.html', {'form': form})


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def file_list(request):
    files = UploadedFile.objects.select_related('uploaded_by').order_by('-uploaded_at')
    return render(request, 'core/file_list.html', {
        'files': files,
        'is_officer': is_officer(request.user),
    })


def get_or_create_conversation(user1, user2):
    """Find or create a conversation between 2 users."""
    conv = Conversation.objects.filter(participants=user1).filter(participants=user2).first()
    if conv is None:
        conv = Conversation.objects.create()
        conv.participants.add(user1, user2)
    return conv


def get_or_create_dm(user1, user2):
    """Find or create a DM (no team) conversation between 2 users."""
    conv = (
        Conversation.objects.filter(team=None, participants=user1)
        .filter(participants=user2)
        .first()
    )
    if conv is None:
        conv = Conversation.objects.create()
        conv.participants.add(user1, user2)
    return conv


def home(request):
    context = {}
    if request.user.is_authenticated:
        profile = getattr(request.user, 'profile', None)
        context['is_officer'] = profile and profile.role == 'officer'
        context['is_admin'] = profile and profile.role == 'admin'

        if profile and profile.role != 'admin':
            now = timezone.now()
            leagues = League.objects.annotate(team_count=Count("teams", distinct=True)).order_by("name")
            context['leagues'] = leagues

            if context['is_officer']:
                upcoming = (
                    Game.objects.filter(start_at__gte=now, status="scheduled")
                    .select_related("home_team", "away_team", "home_team__league")
                    .order_by("start_at")[:5]
                )
                context['upcoming_game_rows'] = [
                    {"game": g, "my_team": None, "opponent": None, "is_home": None} for g in upcoming
                ]
            else:
                team_ids = list(
                    TeamMembership.objects.filter(user=request.user).values_list("team_id", flat=True)
                )
                team_id_set = set(team_ids)
                context['has_team'] = bool(team_ids)

                context['my_memberships'] = list(
                    TeamMembership.objects.filter(user=request.user)
                    .select_related("team", "team__league")
                    .order_by("team__league__name", "team__name")
                )

                if team_ids:
                    upcoming = (
                        Game.objects.filter(start_at__gte=now, status="scheduled")
                        .filter(Q(home_team_id__in=team_id_set) | Q(away_team_id__in=team_id_set))
                        .select_related("home_team", "away_team", "home_team__league")
                        .order_by("start_at")[:5]
                    )
                    rows = []
                    for g in upcoming:
                        is_home = g.home_team_id in team_id_set
                        rows.append({
                            "game": g,
                            "my_team": g.home_team if is_home else g.away_team,
                            "opponent": g.away_team if is_home else g.home_team,
                            "is_home": is_home,
                        })
                    context['upcoming_game_rows'] = rows

                    recent = (
                        Game.objects.filter(status="final")
                        .filter(Q(home_team_id__in=team_id_set) | Q(away_team_id__in=team_id_set))
                        .select_related("home_team", "away_team")
                        .order_by("-start_at")
                        .first()
                    )
                    if recent:
                        is_home = recent.home_team_id in team_id_set
                        context['recent_game'] = recent
                        context['recent_my_team'] = recent.home_team if is_home else recent.away_team
                        context['recent_opponent'] = recent.away_team if is_home else recent.home_team
                        context['recent_my_score'] = recent.home_score if is_home else recent.away_score
                        context['recent_opp_score'] = recent.away_score if is_home else recent.home_score
                else:
                    context['upcoming_game_rows'] = []

    return render(request, 'home.html', context)


@user_passes_test(is_officer)
def president_dashboard(request):
    members = UserProfile.objects.exclude(role='admin')
    context = {
        'total_members': members.count(),
        'basic_count': members.filter(role='basic').count(),
        'officer_count': members.filter(role='officer').count(),
        'recent_files': UploadedFile.objects.order_by('-uploaded_at')[:5],
        'recent_members': members.order_by('-user__date_joined')[:5],
    }
    return render(request, 'president_dashboard.html', context)


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def my_schedule(request):
    """Upcoming games for teams the current user belongs to."""
    if is_officer(request.user):
        return redirect("master_schedule")

    team_ids = list(
        TeamMembership.objects.filter(user=request.user).values_list("team_id", flat=True)
    )
    if not team_ids:
        return render(request, "my_schedule.html", {"rows": []})

    team_id_set = set(team_ids)
    now = timezone.now()
    games = (
        Game.objects.filter(start_at__gte=now, status="scheduled")
        .filter(Q(home_team_id__in=team_id_set) | Q(away_team_id__in=team_id_set))
        .select_related("home_team", "away_team", "home_team__league")
        .order_by("start_at")[:20]
    )

    rows = []
    for g in games:
        if g.home_team_id in team_id_set:
            rows.append({"game": g, "my_team": g.home_team, "opponent": g.away_team})
        else:
            rows.append({"game": g, "my_team": g.away_team, "opponent": g.home_team})

    return render(request, "my_schedule.html", {"rows": rows})


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def league_list(request):
    """Browse all leagues with inline accordion dropdowns showing teams."""
    from collections import defaultdict

    user_is_officer = is_officer(request.user)

    leagues = list(
        League.objects.annotate(team_count=Count("teams", distinct=True)).order_by("name")
    )

    all_teams = list(
        Team.objects.annotate(member_count=Count("memberships", distinct=True)).order_by("name")
    )
    team_by_id = {t.id: t for t in all_teams}
    teams_by_league = defaultdict(list)
    for t in all_teams:
        teams_by_league[t.league_id].append(t)

    # Compute W/L/T from final games for all teams in one pass
    records = {t.id: {"w": 0, "l": 0, "t_": 0} for t in all_teams}
    all_team_ids = set(team_by_id.keys())
    final_games = Game.objects.filter(status="final").values(
        "home_team_id", "away_team_id", "home_score", "away_score"
    )
    for g in final_games:
        h, a = g["home_team_id"], g["away_team_id"]
        if h not in all_team_ids or a not in all_team_ids:
            continue
        hs, as_ = g["home_score"], g["away_score"]
        if hs is None or as_ is None:
            continue
        if hs > as_:
            records[h]["w"] += 1
            records[a]["l"] += 1
        elif as_ > hs:
            records[a]["w"] += 1
            records[h]["l"] += 1
        else:
            records[h]["t_"] += 1
            records[a]["t_"] += 1

    def total_record(team_id):
        t = team_by_id[team_id]
        r = records[team_id]
        return {
            "total_w": r["w"] + t.wins_adj,
            "total_l": r["l"] + t.losses_adj,
            "total_t": r["t_"] + t.ties_adj,
        }

    # User membership / pending request info
    user_team_by_league = {}
    pending_team_ids = set()
    warn_by_league = {}
    if not user_is_officer:
        mems = list(
            TeamMembership.objects.filter(user=request.user).select_related("team")
        )
        for mem in mems:
            user_team_by_league[mem.league_id] = mem.team_id
        pending_team_ids = set(
            TeamJoinRequest.objects.filter(
                user=request.user, status="pending"
            ).values_list("team_id", flat=True)
        )
        for mem in mems:
            if TeamMembership.objects.filter(team=mem.team).count() == 1:
                warn_by_league[mem.league_id] = mem.team.name

    league_data = []
    for league in leagues:
        lg_teams = teams_by_league.get(league.id, [])
        user_team_id = user_team_by_league.get(league.id)
        team_rows = [
            {
                "team": t,
                "member_count": t.member_count,
                "is_member": t.id == user_team_id,
                "has_pending_request": t.id in pending_team_ids,
                "record": total_record(t.id),
            }
            for t in lg_teams
        ]
        league_data.append({
            "league": league,
            "team_rows": team_rows,
            "warn_disband": league.id in warn_by_league,
            "current_team_name": warn_by_league.get(league.id, ""),
        })

    return render(request, "leagues/league_list.html", {
        "league_data": league_data,
        "is_officer": user_is_officer,
    })


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def league_teams(request, league_id):
    """Browse teams in one league; join adds a TeamMembership for the current user."""
    league = get_object_or_404(League, pk=league_id)
    teams = list(
        Team.objects.filter(league=league)
        .annotate(member_count=Count("memberships", distinct=True))
        .order_by("name")
    )
    membership = TeamMembership.objects.filter(
        user=request.user, league=league
    ).first()
    user_team_id_in_league = membership.team_id if membership else None

    pending_request_team_ids = set()
    if not is_officer(request.user):
        pending_request_team_ids = set(
            TeamJoinRequest.objects.filter(
                user=request.user, team__league=league, status="pending"
            ).values_list("team_id", flat=True)
        )

    # Compute standings from final games
    team_id_set = {t.id for t in teams}
    records = {t.id: {"team": t, "w": 0, "l": 0, "t": 0} for t in teams}
    final_games = (
        Game.objects.filter(status="final")
        .filter(Q(home_team__league=league) | Q(away_team__league=league))
        .values("home_team_id", "away_team_id", "home_score", "away_score")
    )
    for g in final_games:
        h, a = g["home_team_id"], g["away_team_id"]
        if h not in team_id_set or a not in team_id_set:
            continue
        hs, as_ = g["home_score"], g["away_score"]
        if hs is None or as_ is None:
            continue
        if hs > as_:
            records[h]["w"] += 1
            records[a]["l"] += 1
        elif as_ > hs:
            records[a]["w"] += 1
            records[h]["l"] += 1
        else:
            records[h]["t"] += 1
            records[a]["t"] += 1

    for rec in records.values():
        rec["total_w"] = rec["w"] + rec["team"].wins_adj
        rec["total_l"] = rec["l"] + rec["team"].losses_adj
        rec["total_t"] = rec["t"] + rec["team"].ties_adj

    standings = sorted(
        records.values(),
        key=lambda r: (-r["total_w"], r["total_l"], r["team"].name),
    )

    team_rows = [
        {
            "team": t,
            "member_count": t.member_count,
            "is_member": t.id == user_team_id_in_league,
            "has_pending_request": t.id in pending_request_team_ids,
            "record": records[t.id],
        }
        for t in teams
    ]

    warn_disband = False
    current_team_name = ""
    if membership and not is_officer(request.user):
        if TeamMembership.objects.filter(team=membership.team).count() == 1:
            warn_disband = True
            current_team_name = membership.team.name

    return render(
        request,
        "leagues/league_teams.html",
        {
            "league": league,
            "team_rows": team_rows,
            "standings": standings,
            "is_officer": is_officer(request.user),
            "warn_disband": warn_disband,
            "current_team_name": current_team_name,
        },
    )


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def team_detail(request, team_id):
    team = get_object_or_404(
        Team.objects.select_related("league"),
        pk=team_id,
    )
    memberships = (
        TeamMembership.objects.filter(team=team)
        .select_related("user", "user__profile")
        .order_by("-is_captain", "joined_at")
    )
    is_member = TeamMembership.objects.filter(
        user=request.user, team=team
    ).exists()
    _is_captain = is_team_captain(request.user, team)
    _can_manage = is_officer(request.user) or _is_captain
    now = timezone.now()
    upcoming_games = (
        Game.objects.filter(
            Q(home_team=team) | Q(away_team=team),
            start_at__gte=now,
            status="scheduled",
        )
        .select_related("home_team", "away_team", "home_team__league")
        .order_by("start_at")[:20]
    )
    pending_requests = []
    if _can_manage:
        pending_requests = list(
            TeamJoinRequest.objects.filter(team=team, status="pending")
            .select_related("user")
            .order_by("requested_at")
        )
    user_join_request = None
    if not is_officer(request.user) and not is_member:
        user_join_request = TeamJoinRequest.objects.filter(
            user=request.user, team=team
        ).first()
    past_games = (
        Game.objects.filter(Q(home_team=team) | Q(away_team=team))
        .filter(Q(status="final") | Q(start_at__lt=now))
        .select_related("home_team", "away_team")
        .order_by("-start_at")[:15]
    )

    # Compute league standings for this team's league
    league_teams_qs = list(
        Team.objects.filter(league=team.league)
        .annotate(member_count=Count("memberships", distinct=True))
    )
    lg_team_ids = {t.id for t in league_teams_qs}
    lg_records = {t.id: {"team": t, "w": 0, "l": 0, "t": 0} for t in league_teams_qs}
    lg_final_games = (
        Game.objects.filter(status="final")
        .filter(Q(home_team__league=team.league) | Q(away_team__league=team.league))
        .values("home_team_id", "away_team_id", "home_score", "away_score")
    )
    for g in lg_final_games:
        h, a = g["home_team_id"], g["away_team_id"]
        if h not in lg_team_ids or a not in lg_team_ids:
            continue
        hs, as_ = g["home_score"], g["away_score"]
        if hs is None or as_ is None:
            continue
        if hs > as_:
            lg_records[h]["w"] += 1
            lg_records[a]["l"] += 1
        elif as_ > hs:
            lg_records[a]["w"] += 1
            lg_records[h]["l"] += 1
        else:
            lg_records[h]["t"] += 1
            lg_records[a]["t"] += 1
    for rec in lg_records.values():
        rec["total_w"] = rec["w"] + rec["team"].wins_adj
        rec["total_l"] = rec["l"] + rec["team"].losses_adj
        rec["total_t"] = rec["t"] + rec["team"].ties_adj
    league_standings = sorted(
        lg_records.values(),
        key=lambda r: (-r["total_w"], r["total_l"], r["team"].name),
    )
    team_rank = next((i + 1 for i, r in enumerate(league_standings) if r["team"].id == team.id), None)
    team_record = lg_records.get(team.id)

    team_conv = Conversation.objects.filter(team=team).first()
    warn_disband = False
    current_team_name = ""
    if not is_member and not is_officer(request.user):
        existing_mem = TeamMembership.objects.filter(
            user=request.user, league=team.league
        ).select_related("team").first()
        if existing_mem and existing_mem.team_id != team.id:
            if TeamMembership.objects.filter(team=existing_mem.team).count() == 1:
                warn_disband = True
                current_team_name = existing_mem.team.name
    return render(
        request,
        "leagues/team_detail.html",
        {
            "team": team,
            "memberships": memberships,
            "is_officer": is_officer(request.user),
            "is_member": is_member,
            "is_captain": _is_captain,
            "can_manage": _can_manage,
            "upcoming_games": upcoming_games,
            "pending_requests": pending_requests,
            "user_join_request": user_join_request,
            "past_games": past_games,
            "team_conv": team_conv,
            "warn_disband": warn_disband,
            "current_team_name": current_team_name,
            "league_standings": league_standings,
            "team_rank": team_rank,
            "team_record": team_record,
            "from_my_teams": request.GET.get("from") == "my-teams",
        },
    )


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
@require_POST
def team_join(request, team_id):
    """Join an open team directly, or submit a join request for a private team."""
    if is_officer(request.user):
        messages.info(request, "Officers manage teams and cannot join teams.")
        team = get_object_or_404(Team.objects.select_related("league"), pk=team_id)
        return redirect("league_teams", league_id=team.league_id)

    team = get_object_or_404(Team.objects.select_related("league"), pk=team_id)

    if team.is_private:
        if TeamMembership.objects.filter(user=request.user, team=team).exists():
            messages.info(request, f'You are already on "{team.name}".')
            return redirect("team_detail", team_id=team.id)
        req, created = TeamJoinRequest.objects.get_or_create(
            user=request.user, team=team,
            defaults={"status": "pending"},
        )
        if not created and req.status == "pending":
            messages.info(request, f'You already have a pending request for "{team.name}".')
        elif not created and req.status == "denied":
            req.status = "pending"
            req.save()
            messages.success(request, f'Your request to join "{team.name}" has been resubmitted.')
        else:
            messages.success(request, f'Your request to join "{team.name}" has been submitted.')
        return redirect("team_detail", team_id=team.id)

    with transaction.atomic():
        existing = TeamMembership.objects.filter(
            user=request.user, league=team.league
        ).select_related("team").first()
        prev_team_id = existing.team_id if existing else None
        old_team = existing.team if (existing and existing.team_id != team.id) else None

        obj, created = TeamMembership.objects.update_or_create(
            user=request.user,
            league=team.league,
            defaults={"team": team, "is_captain": False},
        )
        if not TeamMembership.objects.filter(team=team, is_captain=True).exists():
            obj.is_captain = True
            obj.save()

        if old_team and not TeamMembership.objects.filter(team=old_team).exists():
            old_team.delete()

    if not created and prev_team_id == team.id:
        messages.info(request, f'You are already on "{team.name}".')
    elif not created:
        messages.success(
            request,
            f'You switched to "{team.name}" in {team.league.name} (one team per league).',
        )
    else:
        messages.success(request, f'You joined "{team.name}" in {team.league.name}.')
    return redirect("team_detail", team_id=team.id)


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def apply_page(request):
    return render(request, "apply.html", {"is_officer": is_officer(request.user)})


@login_required
@user_passes_test(is_officer, login_url='/')
def league_create(request):
    if request.method == "POST":
        form = LeagueForm(request.POST)
        if form.is_valid():
            league = form.save()
            return redirect("league_teams", league_id=league.id)
    else:
        form = LeagueForm()
    return render(request, "leagues/league_form.html", {"form": form, "mode": "create"})


@login_required
@user_passes_test(is_officer, login_url='/')
def league_edit(request, league_id):
    league = get_object_or_404(League, pk=league_id)
    if request.method == "POST":
        form = LeagueForm(request.POST, instance=league)
        if form.is_valid():
            form.save()
            return redirect("league_teams", league_id=league.id)
    else:
        form = LeagueForm(instance=league)
    return render(request, "leagues/league_form.html", {"form": form, "league": league, "mode": "edit"})


@login_required
@user_passes_test(is_officer, login_url='/')
@require_POST
def league_delete(request, league_id):
    league = get_object_or_404(League, pk=league_id)
    league.delete()
    return redirect("league_list")


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def my_teams(request):
    """My Teams page — shows user's teams with logo, captain, etc."""
    if is_officer(request.user):
        return redirect('league_list')
    memberships = (
        TeamMembership.objects.filter(user=request.user)
        .select_related('team', 'team__league')
        .order_by('team__league__name', 'team__name')
    )
    team_data = []
    for m in memberships:
        captain_mem = (
            TeamMembership.objects.filter(team=m.team, is_captain=True)
            .select_related('user', 'user__profile')
            .first()
        )
        team_data.append({
            'membership': m,
            'team': m.team,
            'is_captain': m.is_captain,
            'captain': captain_mem.user if captain_mem else None,
        })
    return render(request, 'my_teams.html', {
        'team_data': team_data,
        'is_officer': False,
    })


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def team_create(request, league_id):
    league = get_object_or_404(League, pk=league_id)
    if request.method == "POST":
        form = TeamForm(request.POST, request.FILES)
        if form.is_valid():
            team = form.save(commit=False)
            team.league = league
            team.save()
            if not is_officer(request.user):
                with transaction.atomic():
                    old_mem = TeamMembership.objects.filter(
                        user=request.user, league=league
                    ).select_related("team").first()
                    old_team = old_mem.team if old_mem else None
                    TeamMembership.objects.update_or_create(
                        user=request.user,
                        league=league,
                        defaults={"team": team, "is_captain": True},
                    )
                    if old_team and not TeamMembership.objects.filter(team=old_team).exists():
                        old_team.delete()
                return redirect("team_detail", team_id=team.id)
            return redirect("league_teams", league_id=league.id)
    else:
        form = TeamForm()
    return render(
        request,
        "leagues/team_form.html",
        {"form": form, "league": league, "mode": "create"},
    )


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def team_edit(request, team_id):
    team = get_object_or_404(Team.objects.select_related("league"), pk=team_id)
    if not can_manage_team(request.user, team):
        return redirect("team_detail", team_id=team.id)
    if request.method == "POST":
        form = TeamForm(request.POST, request.FILES, instance=team)
        if form.is_valid():
            form.save()
            return redirect("league_teams", league_id=team.league_id)
    else:
        form = TeamForm(instance=team)
    return render(
        request,
        "leagues/team_form.html",
        {"form": form, "league": team.league, "team": team, "mode": "edit"},
    )


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
@require_POST
def team_delete(request, team_id):
    team = get_object_or_404(Team.objects.select_related("league"), pk=team_id)
    if not can_manage_team(request.user, team):
        return redirect("team_detail", team_id=team.id)
    league_id = team.league_id
    team.delete()
    return redirect("league_teams", league_id=league_id)


@login_required
@user_passes_test(is_officer, login_url='/')
def game_manage(request):
    games = (
        Game.objects.select_related("home_team", "away_team", "home_team__league")
        .order_by("start_at")
    )
    return render(request, "games/manage.html", {"games": games})


@login_required
@user_passes_test(is_officer, login_url='/')
def master_schedule(request):
    games = (
        Game.objects.filter(start_at__gte=timezone.now())
        .select_related("home_team", "away_team", "home_team__league")
        .order_by("start_at")
    )
    return render(request, "games/master_schedule.html", {"games": games})


@login_required
@user_passes_test(is_officer, login_url='/')
def game_create(request):
    if request.method == "POST":
        form = GameForm(request.POST)
        if form.is_valid():
            game = form.save(commit=False)
            if game.home_team_id == game.away_team_id:
                form.add_error("away_team", "Away team must be different from home team.")
            elif game.home_team.league_id != game.away_team.league_id:
                form.add_error("away_team", "Teams must be in the same league.")
            else:
                game.save()
                return redirect("game_manage")
    else:
        form = GameForm()
    team_leagues = json.dumps({str(t["id"]): t["league_id"] for t in Team.objects.values("id", "league_id")})
    return render(request, "games/game_form.html", {"form": form, "mode": "create", "team_leagues": team_leagues})


@login_required
@user_passes_test(is_officer, login_url='/')
def game_edit(request, game_id):
    game = get_object_or_404(Game, pk=game_id)
    if request.method == "POST":
        form = GameForm(request.POST, instance=game)
        if form.is_valid():
            updated = form.save(commit=False)
            if updated.home_team_id == updated.away_team_id:
                form.add_error("away_team", "Away team must be different from home team.")
            elif updated.home_team.league_id != updated.away_team.league_id:
                form.add_error("away_team", "Teams must be in the same league.")
            else:
                updated.save()
                return redirect("game_manage")
    else:
        form = GameForm(instance=game)
    team_leagues = json.dumps({str(t["id"]): t["league_id"] for t in Team.objects.values("id", "league_id")})
    return render(
        request,
        "games/game_form.html",
        {"form": form, "game": game, "mode": "edit", "team_leagues": team_leagues},
    )


@login_required
@user_passes_test(is_officer, login_url='/')
@require_POST
def game_delete(request, game_id):
    game = get_object_or_404(Game, pk=game_id)
    game.delete()
    return redirect("game_manage")


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def profile(request):
    user_profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'avatar':
            avatar_form = AvatarForm(request.POST, request.FILES, instance=user_profile)
            info_form = ProfileInfoForm(instance=request.user, initial={'display_name': user_profile.display_name})
            if avatar_form.is_valid():
                avatar_form.save()
                return redirect('profile')
        else:
            info_form = ProfileInfoForm(request.POST, instance=request.user)
            avatar_form = AvatarForm(instance=user_profile)
            if info_form.is_valid():
                info_form.save()
                user_profile.display_name = info_form.cleaned_data.get('display_name', '')
                user_profile.save()
                return redirect('profile')
    else:
        avatar_form = AvatarForm(instance=user_profile)
        info_form = ProfileInfoForm(instance=request.user, initial={'display_name': user_profile.display_name})
    return render(request, "profile.html", {
        "profile": user_profile,
        "avatar_form": avatar_form,
        "info_form": info_form,
        "is_officer": is_officer(request.user),
    })


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def conversation_list(request):
    """Team group chats and DMs for the current user."""
    memberships = (
        TeamMembership.objects.filter(user=request.user)
        .select_related('team', 'team__league')
        .order_by('team__league__name', 'team__name')
    )
    team_chats = []
    for m in memberships:
        conv, _ = Conversation.objects.get_or_create(team=m.team)
        last_msg = conv.messages.select_related('sender', 'sender__profile').order_by('-sent_at').first()
        team_chats.append({
            'team': m.team,
            'conversation': conv,
            'last_message': last_msg,
        })

    dms = []
    if is_officer(request.user):
        dm_convs = (
            Conversation.objects.filter(team=None, participants=request.user)
            .order_by('-updated_at')
        )
        for conv in dm_convs:
            other = conv.participants.exclude(pk=request.user.pk).select_related('profile').first()
            last_msg = conv.messages.select_related('sender', 'sender__profile').order_by('-sent_at').first()
            dms.append({'conversation': conv, 'other_user': other, 'last_message': last_msg})

    return render(request, 'conversation_list.html', {
        'team_chats': team_chats,
        'dms': dms,
        'is_officer': is_officer(request.user),
    })


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def conversation_detail(request, pk):
    """Team group chat or DM."""
    conversation = get_object_or_404(Conversation, pk=pk)

    if conversation.team:
        if not TeamMembership.objects.filter(user=request.user, team=conversation.team).exists():
            return redirect('conversation_list')
        is_dm = False
        other_user = None
        members = (
            TeamMembership.objects.filter(team=conversation.team)
            .select_related('user', 'user__profile')
            .order_by('-is_captain', 'user__username')
        )
    else:
        if not is_officer(request.user) or not conversation.participants.filter(pk=request.user.pk).exists():
            return redirect('conversation_list')
        is_dm = True
        other_user = conversation.participants.exclude(pk=request.user.pk).select_related('profile').first()
        members = []

    if request.method == 'POST':
        form = MessageForm(request.POST)
        if form.is_valid():
            msg = form.save(commit=False)
            msg.conversation = conversation
            msg.sender = request.user
            msg.save()
            conversation.save()
            return redirect('conversation_detail', pk=pk)
    else:
        form = MessageForm()

    raw_msgs = list(
        conversation.messages
        .select_related('sender', 'sender__profile')
        .order_by('sent_at')
    )
    for i, msg in enumerate(raw_msgs):
        prev = raw_msgs[i - 1] if i > 0 else None
        msg.is_first_in_group = (prev is None or prev.sender_id != msg.sender_id)

    return render(request, 'conversation_detail.html', {
        'conversation': conversation,
        'team': conversation.team,
        'is_dm': is_dm,
        'other_user': other_user,
        'messages': raw_msgs,
        'form': form,
        'members': members,
        'is_officer': is_officer(request.user),
    })


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def conversation_create(request):
    """Officer-only: pick a user to start a DM."""
    if not is_officer(request.user):
        return redirect('conversation_list')
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        if user_id:
            target = get_object_or_404(User, pk=user_id)
            conv = get_or_create_dm(request.user, target)
            return redirect('conversation_detail', pk=conv.pk)
        return redirect('conversation_list')
    users = (
        User.objects.exclude(pk=request.user.pk)
        .exclude(profile__role='admin')
        .select_related('profile')
        .order_by('username')
    )
    return render(request, 'conversation_create.html', {'users': users})


@login_required
@user_passes_test(is_officer, login_url='/')
def delete_file(request, pk):
    file_obj = get_object_or_404(UploadedFile, pk=pk)

    # Delete file from S3
    file_obj.file.delete(save=False)

    # Delete DB record
    file_obj.delete()

    return redirect('file_list')


@user_passes_test(is_user_admin, login_url='/')
def user_admin_dashboard(request):
    users = UserProfile.objects.exclude(role="admin")
    return render(request, "user_admin_dashboard.html", {"users": users})


@user_passes_test(is_user_admin)
def change_user_role(request, user_id):
    profile = get_object_or_404(UserProfile, user_id=user_id)

    # 1. User Admins cannot edit other User Admins
    if profile.role == "admin":
        return redirect('user_admin_dashboard')

    if request.method == 'POST':
        new_role = request.POST.get("role", "").strip().lower()
        allowed_roles = {"basic", "officer"}
        if new_role not in allowed_roles:
            return redirect("user_admin_dashboard")

        profile.role = new_role
        profile.save()

        return redirect('user_admin_dashboard')

    return render(request, 'change_user_role.html', {
        'profile': profile,
        'user': profile.user,
    })


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
@require_POST
def team_request_action(request, request_id):
    """Officer or captain approves or denies a pending join request."""
    join_req = get_object_or_404(TeamJoinRequest, pk=request_id)
    if not can_manage_team(request.user, join_req.team):
        return redirect("team_detail", team_id=join_req.team_id)
    action = request.POST.get("action")
    if action == "approve":
        with transaction.atomic():
            join_req.status = "approved"
            join_req.save()
            old_mem = TeamMembership.objects.filter(
                user=join_req.user, league=join_req.team.league
            ).select_related("team").first()
            old_team = old_mem.team if (old_mem and old_mem.team_id != join_req.team_id) else None
            new_mem, _ = TeamMembership.objects.update_or_create(
                user=join_req.user,
                league=join_req.team.league,
                defaults={"team": join_req.team, "is_captain": False},
            )
            if not TeamMembership.objects.filter(team=join_req.team, is_captain=True).exists():
                new_mem.is_captain = True
                new_mem.save()
            if old_team and not TeamMembership.objects.filter(team=old_team).exists():
                old_team.delete()
        messages.success(request, f'Approved {join_req.user.username} for "{join_req.team.name}".')
    elif action == "deny":
        join_req.status = "denied"
        join_req.save()
        messages.info(request, f'Denied {join_req.user.username} for "{join_req.team.name}".')
    return redirect("team_detail", team_id=join_req.team_id)


@login_required
@require_POST
def team_kick(request, team_id, user_id):
    """Officer or captain removes a member from the team."""
    team = get_object_or_404(Team, pk=team_id)
    if not can_manage_team(request.user, team):
        return redirect("team_detail", team_id=team_id)
    if user_id == request.user.id:
        messages.info(request, "You can't remove yourself.")
        return redirect("team_detail", team_id=team_id)
    membership = get_object_or_404(TeamMembership, team=team, user_id=user_id)
    kicked_username = membership.user.username
    membership.delete()
    messages.success(request, f"Removed {kicked_username} from the team.")
    return redirect("team_detail", team_id=team_id)


@login_required
@user_passes_test(is_officer, login_url='/')
def team_record_edit(request, team_id):
    """Officer: manually adjust a team's W/L/T record."""
    team = get_object_or_404(Team.objects.select_related("league"), pk=team_id)
    if request.method == "POST":
        form = TeamRecordForm(request.POST, instance=team)
        if form.is_valid():
            form.save()
            return redirect("league_teams", league_id=team.league_id)
    else:
        form = TeamRecordForm(instance=team)

    now = timezone.now()
    final_games = (
        Game.objects.filter(Q(home_team=team) | Q(away_team=team), status="final")
        .values("home_team_id", "away_team_id", "home_score", "away_score")
    )
    w = l = t = 0
    for g in final_games:
        hs, as_ = g["home_score"], g["away_score"]
        if hs is None or as_ is None:
            continue
        if g["home_team_id"] == team.id:
            if hs > as_:
                w += 1
            elif as_ > hs:
                l += 1
            else:
                t += 1
        else:
            if as_ > hs:
                w += 1
            elif hs > as_:
                l += 1
            else:
                t += 1
    return render(request, "leagues/team_record_form.html", {
        "team": team,
        "form": form,
        "computed_w": w,
        "computed_l": l,
        "computed_t": t,
    })


@login_required
@require_POST
def team_transfer_captain(request, team_id, user_id):
    """Officer or captain transfers the captain role to another member."""
    team = get_object_or_404(Team, pk=team_id)
    if not can_manage_team(request.user, team):
        return redirect("team_detail", team_id=team_id)
    new_cap = get_object_or_404(TeamMembership, team=team, user_id=user_id)
    with transaction.atomic():
        TeamMembership.objects.filter(team=team, is_captain=True).update(is_captain=False)
        new_cap.is_captain = True
        new_cap.save()
    messages.success(request, f"Captain transferred to {new_cap.user.username}.")
    return redirect("team_detail", team_id=team_id)
