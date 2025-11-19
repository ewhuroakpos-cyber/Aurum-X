from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.urls import reverse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from django.conf import settings
from .forms import CustomUserCreationForm, CustomAuthenticationForm, MembershipTierForm


def signin_view(request):
    """Sign in view"""
    if request.user.is_authenticated:
        return redirect('dashboard:dashboard')
    
    if request.method == 'POST':
        form = CustomAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {user.first_name}!')
                if user.is_authenticated and user.is_staff:
                    return redirect('admin_dashboard:dashboard')
                else:
                    return redirect('dashboard:dashboard')
            else:
                messages.error(request, 'Invalid email or password.')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = CustomAuthenticationForm()
    
    context = {
        'form': form,
        'page_title': 'Sign in to AurumX',
        'current_language': getattr(request, 'LANGUAGE_CODE', 'en'),
    }
    return render(request, 'authentication/signin.html', context)


def signup_view(request):
    """Sign up view"""
    if request.user.is_authenticated:
        return redirect('dashboard:dashboard')
    
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            
            # Automatically create investor profile for new user
            from investors.models import Investor
            investor, created = Investor.objects.get_or_create(
                user=user,
                defaults={
                    'name': f"{user.first_name} {user.last_name}".strip() or user.username,
                    'email': user.email,
                    'investor_type': 'individual',
                    'status': 'active',
                    'kyc_verified': False,
                    'aml_verified': False,
                    'country': '',
                    'risk_tolerance': 'moderate'
                }
            )
            
            # Specify the backend for login
            backend = settings.AUTHENTICATION_BACKENDS[0]  # Use ModelBackend for new users
            login(request, user, backend=backend)
            messages.success(request, f'Welcome to AurumX, {user.first_name}!')
            return redirect('dashboard:dashboard')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = CustomUserCreationForm()
    
    context = {
        'form': form,
        'page_title': 'Join AurumX',
        'current_language': getattr(request, 'LANGUAGE_CODE', 'en'),
    }
    return render(request, 'authentication/signup.html', context)


@login_required
def membership_selection_view(request):
    """Membership tier selection view"""
    if request.method == 'POST':
        form = MembershipTierForm(request.POST)
        if form.is_valid():
            membership_tier = form.cleaned_data.get('membership_tier')
            investment_amount = form.cleaned_data.get('investment_amount', 0)
            referral_code = form.cleaned_data.get('referral_code', '')
            
            # Store membership selection in session or user profile
            request.session['membership_tier'] = membership_tier
            request.session['investment_amount'] = str(investment_amount)
            request.session['referral_code'] = referral_code
            
            messages.success(request, f'Membership tier selected: {membership_tier.title()}')
            return redirect('authentication:verification')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = MembershipTierForm()
    
    context = {
        'form': form,
        'page_title': 'Select Membership Tier',
        'current_language': request.LANGUAGE_CODE if hasattr(request, 'LANGUAGE_CODE') else 'en',
    }
    return render(request, 'authentication/membership_selection.html', context)


@login_required
def verification_view(request):
    """Account verification view"""
    context = {
        'page_title': 'Verify Your Account',
        'current_language': request.LANGUAGE_CODE if hasattr(request, 'LANGUAGE_CODE') else 'en',
        'membership_tier': request.session.get('membership_tier', 'standard'),
        'investment_amount': request.session.get('investment_amount', '0'),
    }
    return render(request, 'authentication/verification.html', context)


@login_required
def complete_registration_view(request):
    """Complete registration view"""
    if request.method == 'POST':
        # Process verification completion
        # In a real app, this would verify documents, KYC, etc.
        messages.success(request, 'Registration completed successfully!')
        return redirect('dashboard:dashboard')
    
    context = {
        'page_title': 'Complete Registration',
        'current_language': request.LANGUAGE_CODE if hasattr(request, 'LANGUAGE_CODE') else 'en',
    }
    return render(request, 'authentication/complete_registration.html', context)


def signout_view(request):
    """Sign out view"""
    was_admin = request.user.is_staff
    logout(request)
    messages.success(request, 'You have been signed out successfully.')
    if was_admin:
        return redirect('authentication:signin')
    return redirect('website:home')


@login_required
def profile_view(request):
    """User profile view"""
    context = {
        'page_title': 'My Profile',
        'current_language': request.LANGUAGE_CODE if hasattr(request, 'LANGUAGE_CODE') else 'en',
    }
    return render(request, 'authentication/profile.html', context)


def google_oauth_callback(request):
    """Handle Google OAuth callback"""
    if request.user.is_authenticated:
        # User is already logged in via Google OAuth
        return redirect('dashboard:dashboard')
    
    # If user successfully authenticated via Google, redirect to dashboard
    return redirect('dashboard:dashboard')