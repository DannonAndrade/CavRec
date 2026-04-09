from django import forms
from django.contrib.auth import get_user_model
from .models import UploadedFile, UserProfile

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