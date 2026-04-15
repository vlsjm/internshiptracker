from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from django.contrib import messages
from django.utils.decorators import method_decorator
from django.utils import timezone
from django.views.generic import View
from .models import CustomUser, InternProfile, SupervisorProfile, AdminProfile
from .forms import CustomUserCreationForm, InternProfileForm
from .permissions import is_intern, is_supervisor, is_admin
from logging_app.models import HourLog
from datetime import datetime, timedelta
import pytz


def index(request):
    """Landing page."""
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'users/index.html')


@require_http_methods(['GET', 'POST'])
def register(request):
    """User registration page."""
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.username = user.email
            user.save()
            
            # Create profile based on role (defaulting to intern)
            if user.role == 'intern':
                InternProfile.objects.create(user=user)
            elif user.role == 'supervisor':
                SupervisorProfile.objects.create(user=user)
            elif user.role == 'admin':
                AdminProfile.objects.create(user=user)
            
            messages.success(request, 'Registration successful! Please log in.')
            return redirect('users:login')
    else:
        form = CustomUserCreationForm()
    
    return render(request, 'users/register.html', {'form': form})


@require_http_methods(['GET', 'POST'])
def login_view(request):
    """User login page."""
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        
        try:
            user = CustomUser.objects.get(email=email)
            user = authenticate(request, username=user.username, password=password)
            
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {user.first_name}!')
                return redirect('dashboard')
            else:
                messages.error(request, 'Invalid email or password.')
        except CustomUser.DoesNotExist:
            messages.error(request, 'Invalid email or password.')
    
    return render(request, 'users/login.html')


@login_required
def logout_view(request):
    """User logout."""
    logout(request)
    messages.success(request, 'You have been logged out.')
    return redirect('users:index')


@login_required
def dashboard(request):
    """Main dashboard - different content based on user role."""
    # Get current time in Philippines timezone (Asia/Manila)
    ph_tz = pytz.timezone('Asia/Manila')
    current_time_ph = timezone.now().astimezone(ph_tz)
    current_hour = current_time_ph.hour
    
    # Calculate time-based greeting
    if current_hour < 12:
        greeting = "Good morning!"
    elif current_hour < 17:
        greeting = "Good afternoon!"
    else:
        greeting = "Good evening!"
    
    context = {
        'user': request.user,
        'greeting': greeting,
    }
    
    if is_intern(request.user):
        try:
            profile = request.user.intern_profile
            context['profile'] = profile
            completed = profile.completed_hours()
            required = profile.required_hours
            context['completed_hours'] = completed
            context['remaining_hours'] = profile.remaining_hours()
            progress_pct = profile.progress_percentage()
            context['progress_percentage'] = progress_pct
            # Calculate stroke-dasharray for SVG circular progress (circumference = 2πr = 2π(45) ≈ 282.7)
            # We need to show the arc proportional to progress_percentage
            context['stroke_dasharray'] = round((progress_pct / 100.0) * 282.7, 1) if progress_pct > 0 else 0
            
            # Get recent logs
            recent_logs = HourLog.objects.filter(intern=request.user).order_by('-date')[:5]
            context['recent_logs'] = recent_logs
            
            # Weekly summary
            today = timezone.now().date()
            week_start = today - timedelta(days=today.weekday())
            week_logs = HourLog.objects.filter(
                intern=request.user,
                date__gte=week_start
            )
            context['weekly_hours'] = sum(log.total_hours() for log in week_logs)
            
        except InternProfile.DoesNotExist:
            # Provide default values if profile doesn't exist
            context['profile'] = None
            context['completed_hours'] = 0
            context['remaining_hours'] = 0
            context['progress_percentage'] = 0
            context['stroke_dasharray'] = 0
            context['recent_logs'] = []
            context['weekly_hours'] = 0
        except Exception as e:
            # Catch any other errors
            context['profile'] = None
            context['completed_hours'] = 0
            context['remaining_hours'] = 0
            context['progress_percentage'] = 0
            context['stroke_dasharray'] = 0
            context['recent_logs'] = []
            context['weekly_hours'] = 0
            print(f"Dashboard error: {e}")
    
    elif is_supervisor(request.user):
        # Supervisor dashboard - for now, just shows account info
        context['role_name'] = 'Supervisor'
    
    elif is_admin(request.user):
        # Admin dashboard - for now, just shows account info
        context['role_name'] = 'Administrator'
    
    return render(request, 'dashboard.html', context)


@login_required
def profile(request):
    """View and edit user profile."""
    if not is_intern(request.user):
        messages.error(request, 'Only interns have profiles.')
        return redirect('dashboard')
    
    try:
        intern_profile = request.user.intern_profile
    except InternProfile.DoesNotExist:
        # Create if doesn't exist
        intern_profile = InternProfile.objects.create(user=request.user)
    
    if request.method == 'POST':
        form = InternProfileForm(request.POST, instance=intern_profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated successfully!')
            return redirect('users:profile')
    else:
        form = InternProfileForm(instance=intern_profile)
    
    context = {
        'form': form,
        'profile': intern_profile,
    }
    return render(request, 'users/profile.html', context)
