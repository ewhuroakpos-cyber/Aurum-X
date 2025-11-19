from django.urls import path
from . import views

app_name = 'website'

urlpatterns = [
    path('', views.home, name='home'),
    path('about/', views.about, name='about'),
    path('platform/', views.platform, name='platform'),
    path('vaults/', views.vaults, name='vaults'),
    path('technology/', views.technology, name='technology'),
    path('membership/', views.membership, name='membership'),
    path('contact/', views.contact, name='contact'),
]


