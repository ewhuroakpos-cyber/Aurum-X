from django.urls import path
from . import views

app_name = 'authentication'

urlpatterns = [
    path('signin/', views.signin_view, name='signin'),
    path('signup/', views.signup_view, name='signup'),
    path('signout/', views.signout_view, name='signout'),
    path('membership-selection/', views.membership_selection_view, name='membership_selection'),
    path('verification/', views.verification_view, name='verification'),
    path('complete-registration/', views.complete_registration_view, name='complete_registration'),
    path('profile/', views.profile_view, name='profile'),
    path('google-callback/', views.google_oauth_callback, name='google_callback'),
]
