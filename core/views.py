from django.shortcuts import render
from django.contrib.auth.decorators import login_required, user_passes_test

def home(request):
    return render(request, 'home.html')

def is_president(user):
    return user.groups.filter(name="CIOPresident").exists()

@user_passes_test(is_president)
def president_dashboard(request):
    return render(request, "president_dashboard.html")

@login_required
def apply_page(request):
    return render(request, "apply.html")

@login_required
def profile(request):
    return render(request, "profile.html", {"user": request.user})