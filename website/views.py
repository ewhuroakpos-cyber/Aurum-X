from django.shortcuts import render, redirect
from django.core.mail import send_mail
from django.conf import settings
from django.contrib import messages
from django.urls import reverse

from portfolios.models import Vault


def home(request):
    """Main landing page view"""
    context = {
        'page_title': 'AurumX – Tokenized Gold',
        'current_language': request.LANGUAGE_CODE if hasattr(request, 'LANGUAGE_CODE') else 'en',
    }
    return render(request, 'website/home.html', context)


def about(request):
    """About page view"""
    context = {
        'page_title': 'About AurumX',
        'current_language': request.LANGUAGE_CODE if hasattr(request, 'LANGUAGE_CODE') else 'en',
    }
    return render(request, 'website/about.html', context)


def platform(request):
    """Platform page view"""
    platform_features = [
        {
            'title': 'Real-time Pricing & Valuation',
            'desc': 'Live gold pricing, portfolio valuation and transaction settlement with low-latency updates.',
            'icon': 'price'
        },
        {
            'title': 'Institutional Custody & Audits',
            'desc': 'Segregated, insured custody with third-party attestations and scheduled audits.',
            'icon': 'vault'
        },
        {
            'title': 'On-chain Settlement',
            'desc': 'Tokenized ownership backed 1:1 by physical gold, settled via smart contracts.',
            'icon': 'chain'
        },
        {
            'title': 'Advanced Order Types',
            'desc': 'Limit, market, and scheduled orders with execution strategies for institutional clients.',
            'icon': 'orders'
        },
        {
            'title': 'Portfolio Automation',
            'desc': 'Rules-based rebalancing, auto-invest, and notifications to manage exposure automatically.',
            'icon': 'automation'
        },
        {
            'title': 'Reporting & Exports',
            'desc': 'Compliance-ready reports, CSV/PDF exports, and audit trails for all activity.',
            'icon': 'reports'
        },
        {
            'title': 'APIs & Integrations',
            'desc': 'REST APIs, webhooks, and integrations for custodians, brokers, and enterprise systems.',
            'icon': 'api'
        },
        {
            'title': 'Compliance & Security',
            'desc': 'Built-in KYC/AML workflows, role-based access control, and enterprise-grade encryption.',
            'icon': 'shield'
        },
    ]

    context = {
        'page_title': 'AurumX Platform',
        'current_language': request.LANGUAGE_CODE if hasattr(request, 'LANGUAGE_CODE') else 'en',
        'platform_features': platform_features,
        'demo_cta': reverse('authentication:signup')
    }
    return render(request, 'website/platform.html', context)


def vaults(request):
    """Vaults page view"""
    vaults = Vault.objects.filter(is_active=True).order_by('name')

    # Aggregate stats
    total_vaults = vaults.count()
    total_capacity = sum([v.total_capacity for v in vaults]) if total_vaults else 0
    total_holdings = sum([v.current_holdings for v in vaults]) if total_vaults else 0
    avg_utilization = 0
    try:
        avg_utilization = float(sum([float(v.utilization_percentage or 0) for v in vaults]) / total_vaults) if total_vaults else 0
    except Exception:
        avg_utilization = 0

    context = {
        'page_title': 'Global Vault Network',
        'current_language': request.LANGUAGE_CODE if hasattr(request, 'LANGUAGE_CODE') else 'en',
        'vaults': vaults,
        'total_vaults': total_vaults,
        'total_capacity': total_capacity,
        'total_holdings': total_holdings,
        'avg_utilization': avg_utilization,
    }
    return render(request, 'website/vaults.html', context)


def technology(request):
    """Technology page view"""
    features = [
        'Tokenized ownership with on-chain settlement',
        'Auditable vault custody with third-party attestations',
        'Smart contracts enforce allocation and transfers',
        'High-assurance key management and multi-sig custody'
    ]
    context = {
        'page_title': 'AurumX Technology',
        'current_language': request.LANGUAGE_CODE if hasattr(request, 'LANGUAGE_CODE') else 'en',
        'features': features,
    }
    return render(request, 'website/technology.html', context)


def membership(request):
    """Membership page view"""
    context = {
        'page_title': 'AurumX Membership',
        'current_language': request.LANGUAGE_CODE if hasattr(request, 'LANGUAGE_CODE') else 'en',
    }
    return render(request, 'website/membership.html', context)


def contact(request):
    """Contact page view"""
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        message = request.POST.get('message', '').strip()

        if not email or not message:
            messages.error(request, 'Please provide at least your email and a message.')
            return redirect('website:contact')

        # Send email to support (best-effort)
        subject = f'Website contact from {name or email}'
        body = f'From: {name or "Anonymous"} <{email}>\n\n{message}'
        try:
            send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [getattr(settings, 'SUPPORT_EMAIL', settings.DEFAULT_FROM_EMAIL)])
            messages.success(request, 'Thanks — your message has been sent. We will contact you shortly.')
        except Exception:
            # If email backend is not configured, still acknowledge and log
            messages.success(request, 'Thanks — your message was received (email backend may be unavailable).')

        return redirect('website:contact')

    context = {
        'page_title': 'Contact AurumX',
        'current_language': request.LANGUAGE_CODE if hasattr(request, 'LANGUAGE_CODE') else 'en',
    }
    return render(request, 'website/contact.html', context)

def custom_404(request, exception):
    return render(request, '404.html', status=404)