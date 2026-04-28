from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from .models import UploadedFile, UserProfile, Team, Game, League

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
        fields = ['title', 'description', 'category', 'file']
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'Document title'}),
            'description': forms.Textarea(attrs={'placeholder': 'Brief description (optional)', 'rows': 3}),
        }


class AvatarForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ['avatar']


class ProfileInfoForm(forms.ModelForm):
    display_name = forms.CharField(
        max_length=100,
        required=False,
        label='Display name',
        widget=forms.TextInput(attrs={'placeholder': 'How you appear to others'}),
    )

    class Meta:
        model = User
        fields = ['username', 'email']
        widgets = {
            'username': forms.TextInput(attrs={'placeholder': 'Username'}),
            'email': forms.EmailInput(attrs={'placeholder': 'Email address'}),
        }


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
    is_public = forms.BooleanField(
        required=False,
        label="Public team — anyone can join directly without approval",
    )

    class Meta:
        model = Team
        fields = ["name", "description", "logo"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Team name"}),
            "description": forms.Textarea(attrs={"placeholder": "Optional bio or description", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["is_public"].initial = not self.instance.is_private

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.is_private = not self.cleaned_data.get("is_public", False)
        if commit:
            instance.save()
        return instance


class LeagueForm(forms.ModelForm):
    days_of_week = forms.MultipleChoiceField(
        choices=League.DAY_CHOICES,
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Days of week",
    )

    class Meta:
        model = League
        fields = ["name", "description", "gender", "game_time", "location"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "League name"}),
            "description": forms.Textarea(attrs={"placeholder": "Optional description", "rows": 3}),
            "location": forms.TextInput(attrs={"placeholder": "e.g. AFC Gymnasium, Court 3"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.days_of_week:
            self.fields["days_of_week"].initial = self.instance.days_of_week.split(",")

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.days_of_week = ",".join(self.cleaned_data.get("days_of_week", []))
        if commit:
            instance.save()
        return instance


class TeamRecordForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = ["wins_adj", "losses_adj", "ties_adj"]
        labels = {
            "wins_adj": "Win adjustments",
            "losses_adj": "Loss adjustments",
            "ties_adj": "Tie adjustments",
        }
        widgets = {
            "wins_adj": forms.NumberInput(attrs={"min": -99, "max": 99, "style": "width:80px"}),
            "losses_adj": forms.NumberInput(attrs={"min": -99, "max": 99, "style": "width:80px"}),
            "ties_adj": forms.NumberInput(attrs={"min": -99, "max": 99, "style": "width:80px"}),
        }


class GameForm(forms.ModelForm):
    class Meta:
        model = Game
        fields = ["home_team", "away_team", "start_at", "location", "status", "home_score", "away_score"]
        widgets = {
            "start_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "location": forms.TextInput(attrs={"placeholder": "Gym or court location"}),
            "home_score": forms.NumberInput(attrs={"placeholder": "—", "min": "0"}),
            "away_score": forms.NumberInput(attrs={"placeholder": "—", "min": "0"}),
        }
        labels = {
            "home_score": "Home score",
            "away_score": "Away score",
        }