from django.core.management.base import BaseCommand
from django.contrib.sites.models import Site
from allauth.socialaccount.models import SocialApp


class Command(BaseCommand):
    help = 'Set up Google OAuth credentials for AurumX'

    def add_arguments(self, parser):
        parser.add_argument('--client-id', type=str, help='Google OAuth Client ID')
        parser.add_argument('--client-secret', type=str, help='Google OAuth Client Secret')

    def handle(self, *args, **options):
        client_id = options.get('client_id')
        client_secret = options.get('client_secret')
        
        if not client_id or not client_secret:
            self.stdout.write(
                self.style.WARNING(
                    'Please provide Google OAuth credentials:\n'
                    'python manage.py setup_google_oauth --client-id YOUR_CLIENT_ID --client-secret YOUR_CLIENT_SECRET'
                )
            )
            return

        # Get or create the site
        site, created = Site.objects.get_or_create(
            id=1,
            defaults={'name': 'AurumX', 'domain': 'localhost:8000'}
        )
        
        if created:
            self.stdout.write(self.style.SUCCESS('Created site: AurumX'))
        else:
            self.stdout.write(self.style.SUCCESS('Using existing site: AurumX'))

        # Create or update Google OAuth app
        google_app, created = SocialApp.objects.get_or_create(
            provider='google',
            defaults={
                'name': 'AurumX Google OAuth',
                'client_id': client_id,
                'secret': client_secret,
            }
        )
        
        if not created:
            google_app.client_id = client_id
            google_app.secret = client_secret
            google_app.save()
            self.stdout.write(self.style.SUCCESS('Updated Google OAuth app'))
        else:
            self.stdout.write(self.style.SUCCESS('Created Google OAuth app'))

        # Add the site to the app
        google_app.sites.add(site)
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Google OAuth setup complete!\n'
                f'Client ID: {client_id}\n'
                f'Redirect URIs to configure in Google Console:\n'
                f'- http://localhost:8000/accounts/google/login/callback/\n'
                f'- http://127.0.0.1:8000/accounts/google/login/callback/'
            )
        )




