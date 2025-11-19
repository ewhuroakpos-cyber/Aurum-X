"""
URL configuration for aurumx_backend project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.views.i18n import set_language
from django.conf import settings
from django.conf.urls.static import static
from django.conf.urls import handler404
from .api_views import api_root

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('website.urls')),
    path('auth/', include('authentication.urls')),
    path('accounts/', include('allauth.urls')),
    path('dashboard/', include('dashboard.urls')),
    path('admin-dashboard/', include('admin_dashboard.urls')),
    path('api/', api_root, name='api-root'),
    path('api/investors/', include('investors.urls')),
    path('api/transactions/', include('transactions.urls')),
    path('api/portfolios/', include('portfolios.urls')),
    path('api/auth/', include('rest_framework.urls')),
    # Place set-language at the end to avoid conflicts
    path('i18n/setlang/', set_language, name='set_language'),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

handler404 = "website.views.custom_404"


