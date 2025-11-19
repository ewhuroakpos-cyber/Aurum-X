from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.account.adapter import DefaultAccountAdapter
from django.contrib.auth.models import User
from django.contrib.auth import get_user_model
from django.shortcuts import redirect

User = get_user_model()


class CustomSocialAccountAdapter(DefaultSocialAccountAdapter):
    """Custom social account adapter for handling Google OAuth"""
    
    def save_user(self, request, sociallogin, form=None):
        """Save user from social login"""
        user = super().save_user(request, sociallogin, form)
        
        # Set additional user fields if needed
        if sociallogin.account.provider == 'google':
            extra_data = sociallogin.account.extra_data
            
            # Update user with Google profile data
            if 'given_name' in extra_data:
                user.first_name = extra_data.get('given_name', '')
            if 'family_name' in extra_data:
                user.last_name = extra_data.get('family_name', '')
            
            user.save()
        
        return user
    
    def get_connect_redirect_url(self, request, socialaccount):
        """Redirect after connecting social account"""
        return '/dashboard/'
    
    def get_redirect_url(self, request, socialaccount):
        """Redirect after social login"""
        return '/dashboard/'


class CustomAccountAdapter(DefaultAccountAdapter):
    """Custom account adapter"""
    
    def get_login_redirect_url(self, request):
        """Redirect after login"""
        return '/dashboard/'
    
    def get_logout_redirect_url(self, request):
        """Redirect after logout"""
        return '/'




