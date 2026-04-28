from django.conf import settings
from django.db import models

from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

class Conversation(models.Model):
    """Team group chat."""
    team = models.OneToOneField(
        'Team',
        null=True, blank=True,
        on_delete=models.CASCADE,
        related_name='conversation',
    )
    participants = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='conversations',
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']


class Message(models.Model):
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name='messages'
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sent_messages'
    )
    body = models.TextField()
    sent_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['sent_at']

class UserProfile(models.Model):
    ROLE_CHOICES = [
        ("basic", "Basic User"),
        ("officer", "Officer"),
        ("admin", "User Administrator"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile'
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="basic")
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    bio = models.TextField(blank=True)
    display_name = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return f"{self.user.username}'s profile"

@receiver(post_save, sender=User)
def create_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)


class UploadedFile(models.Model):
    CATEGORY_CHOICES = [
        ('rules', 'Game Rules'),
        ('waiver', 'Waiver'),
        ('safety', 'Safety Procedures'),
        ('other', 'Other'),
    ]
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='other')
    file = models.FileField(upload_to="uploads/")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name='uploaded_files',
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class League(models.Model):
    GENDER_CHOICES = [
        ('', 'Any'),
        ('coed', 'Co-ed'),
        ('mens', "Men's"),
        ('womens', "Women's"),
    ]
    GAME_TIME_CHOICES = [
        ('', 'Any time'),
        ('morning', 'Morning (before noon)'),
        ('afternoon', 'Afternoon (noon–5 pm)'),
        ('evening', 'Evening (after 5 pm)'),
    ]
    DAY_CHOICES = [
        ('Mon', 'Mon'), ('Tue', 'Tue'), ('Wed', 'Wed'), ('Thu', 'Thu'),
        ('Fri', 'Fri'), ('Sat', 'Sat'), ('Sun', 'Sun'),
    ]

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True)
    days_of_week = models.CharField(max_length=50, blank=True)  # e.g. "Mon,Wed,Fri"
    game_time = models.CharField(max_length=20, choices=GAME_TIME_CHOICES, blank=True)
    location = models.CharField(max_length=300, blank=True)

    def get_days_display(self):
        if not self.days_of_week:
            return ''
        return ', '.join(self.days_of_week.split(','))

    def __str__(self):
        return self.name


class Team(models.Model):
    league = models.ForeignKey(League, on_delete=models.CASCADE, related_name="teams")
    name = models.CharField(max_length=200)
    is_private = models.BooleanField(default=True)
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to='team_logos/', blank=True, null=True)
    wins_adj = models.SmallIntegerField(default=0)
    losses_adj = models.SmallIntegerField(default=0)
    ties_adj = models.SmallIntegerField(default=0)

    class Meta:
        unique_together = [["league", "name"]]

    def __str__(self):
        return f"{self.name} ({self.league})"


class TeamMembership(models.Model):
    """One row per (user, league): a user can only belong to one team in each league."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="team_memberships",
    )
    league = models.ForeignKey(
        League,
        on_delete=models.CASCADE,
        related_name="team_memberships",
    )
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="memberships")
    joined_at = models.DateTimeField(auto_now_add=True)
    is_captain = models.BooleanField(default=False)

    class Meta:
        unique_together = [["user", "league"]]

    def save(self, *args, **kwargs):
        if self.team_id:
            self.league_id = self.team.league_id
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user} @ {self.team}"


class TeamJoinRequest(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("denied", "Denied"),
    ]
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="join_requests",
    )
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="join_requests")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")
    requested_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [["user", "team"]]

    def __str__(self):
        return f"{self.user} → {self.team} ({self.status})"


class Game(models.Model):
    home_team = models.ForeignKey(
        Team, on_delete=models.CASCADE, related_name="home_games"
    )
    away_team = models.ForeignKey(
        Team, on_delete=models.CASCADE, related_name="away_games"
    )
    start_at = models.DateTimeField()
    location = models.CharField(max_length=300)
    home_score = models.PositiveSmallIntegerField(null=True, blank=True)
    away_score = models.PositiveSmallIntegerField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=[
            ("scheduled", "Scheduled"),
            ("final", "Final"),
        ],
        default="scheduled",
    )

    class Meta:
        ordering = ["start_at"]

    def __str__(self):
        return f"{self.home_team} vs {self.away_team} @ {self.start_at}"
