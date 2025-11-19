from django.utils import translation


class LanguagePreferenceMiddleware:
    """Activate a user's preferred language (if set) for each request.

    This middleware should run after AuthenticationMiddleware so request.user is available.
    If the user has an `investor.preferred_language` value, that language will be activated
    for the duration of the request.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Save current language
        default_lang = translation.get_language()

        try:
            user = getattr(request, 'user', None)
            if user and user.is_authenticated:
                # Try to get investor without importing at module import time
                try:
                    investor = getattr(user, 'investor', None)
                    if investor is None:
                        # some setups store profile differently
                        from investors.models import Investor
                        investor = Investor.objects.filter(user=user).first()
                except Exception:
                    investor = None

                if investor and getattr(investor, 'preferred_language', None):
                    lang = investor.preferred_language
                    if lang:
                        translation.activate(lang)
                        request.LANGUAGE_CODE = lang

        except Exception:
            # Fail silently — don't break requests for language middleware errors
            pass

        response = self.get_response(request)

        # Don't reset language - let Django's LocaleMiddleware handle it
        return response
