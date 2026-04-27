from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from .models import UploadedFile, UserProfile, Team, Game

from .models import Message

User = get_user_model()


class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ['body']
        widgets = {
            'body': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Type your message...'})
        }


class StartConversationForm(forms.Form):
    recipient = forms.ModelChoiceField(
        queryset=User.objects.all().order_by('username'),
        label="Send to"
    )
    body = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'Your message...'}),
        label="Message"
    )

class UploadForm(forms.ModelForm):
    class Meta:
        model = UploadedFile
        fields = ['file']


class AvatarForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ['avatar']


class ChangeUserRoleForm(forms.Form):
    ROLE_CHOICES = [
        ("basic", "Basic User"),
        ("officer", "Officer"),
    ]

    role = forms.ChoiceField(
        choices=ROLE_CHOICES,
        label="Role",
        required=True
    )


class TeamForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = ["name", "is_private"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Team name"}),
        }
        labels = {
            "is_private": "Private team (players must request to join)",
        }


class GameForm(forms.ModelForm):
    class Meta:
        model = Game
        fields = ["home_team", "away_team", "start_at", "location", "status"]
        widgets = {
            "start_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "location": forms.TextInput(attrs={"placeholder": "Gym or court location"}),
        }