from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction
from django.db.models import Q, Count
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import UploadForm, AvatarForm, ChangeUserRoleForm
from .models import UploadedFile, UserProfile

from .models import Conversation, Message, Game, TeamMembership, League, Team
from .forms import MessageForm, StartConversationForm

User = get_user_model()


def is_user_admin(user):
    return user.profile.role == "admin"


def not_user_admin(user):
    """Allows access only to users who are NOT User Administrators."""
    return not is_user_admin(user)


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def upload_file(request):
    if request.method == 'POST':
        form = UploadForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('file_list')
    else:
        form = UploadForm()
    return render(request, 'upload.html', {'form': form})


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def file_list(request):
    files = UploadedFile.objects.all()
    return render(request, 'core/file_list.html', {'files': files})


def get_or_create_conversation(user1, user2):
    """Find or create a conversation between 2 users."""
    conv = Conversation.objects.filter(participants=user1).filter(participants=user2).first()
    if conv is None:
        conv = Conversation.objects.create()
        conv.participants.add(user1, user2)
    return conv


def home(request):
    context = {}
    if request.user.is_authenticated:
        profile = getattr(request.user, 'profile', None)
        context['is_president'] = profile and profile.role == 'ciopresident'
        context['is_admin'] = profile and profile.role == 'admin'
    return render(request, 'home.html', context)


def is_president(user):
    return hasattr(user, "profile") and user.profile.role == "ciopresident"


@user_passes_test(is_president)
def president_dashboard(request):
    members = UserProfile.objects.exclude(role='admin')
    context = {
        'total_members': members.count(),
        'basic_count': members.filter(role='basic').count(),
        'ciomember_count': members.filter(role='ciomember').count(),
        'cioofficer_count': members.filter(role='cioofficer').count(),
        'recent_files': UploadedFile.objects.order_by('-uploaded_at')[:5],
        'recent_members': members.order_by('-user__date_joined')[:5],
    }
    return render(request, 'president_dashboard.html', context)


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def my_schedule(request):
    """Upcoming games for teams the current user belongs to."""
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
    """Browse all leagues; each links to its team list."""
    leagues = League.objects.annotate(team_count=Count("teams", distinct=True)).order_by("name")
    return render(request, "leagues/league_list.html", {"leagues": leagues})


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def league_teams(request, league_id):
    """Browse teams in one league; join adds a TeamMembership for the current user."""
    league = get_object_or_404(League, pk=league_id)
    teams = (
        Team.objects.filter(league=league)
        .annotate(member_count=Count("memberships", distinct=True))
        .order_by("name")
    )
    membership = TeamMembership.objects.filter(
        user=request.user, league=league
    ).first()
    user_team_id_in_league = membership.team_id if membership else None
    team_rows = [
        {
            "team": t,
            "member_count": t.member_count,
            "is_member": t.id == user_team_id_in_league,
        }
        for t in teams
    ]
    return render(
        request,
        "leagues/league_teams.html",
        {"league": league, "team_rows": team_rows},
    )


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
@require_POST
def team_join(request, team_id):
    """Put the user on this team in its league (one team per league; switching replaces)."""
    team = get_object_or_404(Team.objects.select_related("league"), pk=team_id)
    with transaction.atomic():
        obj, created = TeamMembership.objects.update_or_create(
            user=request.user,
            league=team.league,
            defaults={"team": team},
        )
    if not created and obj.team_id == team.id:
        messages.info(request, f'You are already on "{team.name}".')
    elif not created:
        messages.success(
            request,
            f'You switched to "{team.name}" in {team.league.name} (one team per league).',
        )
    else:
        messages.success(request, f'You joined "{team.name}" in {team.league.name}.')
    return redirect("league_teams", league_id=team.league_id)


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def apply_page(request):
    return render(request, "apply.html")


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def profile(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = AvatarForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            return redirect('profile')
    else:
        form = AvatarForm(instance=profile)
    return render(request, "profile.html", {"user": request.user, "profile": profile, "form": form})


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def conversation_list(request):
    """Inbox: list all conversations for the current user."""
    conversations = Conversation.objects.filter(participants=request.user)
    conv_data = []
    for conv in conversations:
        other = conv.get_other_participant(request.user)
        conv_data.append({'conversation': conv, 'other_user': other})
    context = {'conv_data': conv_data}
    return render(request, 'conversation_list.html', context)


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def conversation_detail(request, pk):
    """View a conversation and send replies."""
    conversation = get_object_or_404(Conversation, pk=pk)
    if request.user not in conversation.participants.all():
        return redirect('home')
    messages = conversation.messages.all()
    if request.method == 'POST':
        form = MessageForm(request.POST)
        if form.is_valid():
            msg = form.save(commit=False)
            msg.conversation = conversation
            msg.sender = request.user
            msg.save()
            conversation.save()  # updates updated_at
            return redirect('conversation_detail', pk=pk)
    else:
        form = MessageForm()
    other = conversation.get_other_participant(request.user)
    context = {
        'conversation': conversation,
        'messages': messages,
        'form': form,
        'other_user': other,
    }
    return render(request, 'conversation_detail.html', context)


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def conversation_create(request):
    """Start a new DM."""
    if request.method == 'POST':
        form = StartConversationForm(request.POST)
        if form.is_valid():
            recipient = form.cleaned_data['recipient']
            if recipient.id == request.user.id:
                form.add_error('recipient', "You can't message yourself.")
            else:
                conv = get_or_create_conversation(request.user, recipient)
                body = form.cleaned_data['body']
                Message.objects.create(conversation=conv, sender=request.user, body=body)
                return redirect('conversation_detail', pk=conv.pk)
    else:
        form = StartConversationForm()
    context = {'form': form}
    return render(request, 'conversation_create.html', context)


@login_required
@user_passes_test(not_user_admin, login_url='/user-admin/')
def delete_file(request, pk):
    file_obj = get_object_or_404(UploadedFile, pk=pk)

    # Delete file from S3
    file_obj.file.delete(save=False)

    # Delete DB record
    file_obj.delete()

    return redirect('file_list')


def user_admin_dashboard(request):
    # If the logged-in user is a User Administrator (role="admin")
    if request.user.profile.role == "admin":
        users = UserProfile.objects.exclude(role="admin").exclude(role="ciopresident")
    else:
        # Real admins see everyone
        users = UserProfile.objects.all()

    return render(request, "user_admin_dashboard.html", {"users": users})


@user_passes_test(is_user_admin)
def change_user_role(request, user_id):
    profile = get_object_or_404(UserProfile, user_id=user_id)

    # 1. User Admins cannot edit other User Admins
    if profile.role == "admin":
        return redirect('user_admin_dashboard')

    # 2. User Admins cannot edit a CIO President
    if request.user.profile.role != "admin" and profile.role == "ciopresident":
        return redirect("user_admin_dashboard")

    if request.method == 'POST':
        new_role = request.POST.get("role", "").strip().lower()

        # 3. User Admins cannot assign admin
        if request.user.profile.role != "admin" and new_role == "admin":
            return redirect("user_admin_dashboard")

        # 4. User Admins cannot assign CIO President
        if request.user.profile.role != "admin" and new_role == "ciopresident":
            return redirect("user_admin_dashboard")

        # 5. Save the new role (safe)
        profile.role = new_role
        profile.save()

        return redirect('user_admin_dashboard')

    return render(request, 'change_user_role.html', {
        'profile': profile,
        'user': profile.user,
    })