
from django.utils import translation
from django.conf import settings


class UserPreferencesMiddleware:
    """
    Apply language preferences according to authentication status.

    Authenticated users:
        Use their individual profile preference.

    Anonymous visitors:
        Use their browser language preference cookie.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        language = 'en'

        if request.user.is_authenticated:
            try:
                preferred_language = request.user.profile.preferred_language

                if preferred_language in ['en', 'ne']:
                    language = preferred_language

            except Exception:
                language = 'en'

        else:
            preferred_language = request.COOKIES.get(
                settings.LANGUAGE_COOKIE_NAME,
                'en'
            )

            if preferred_language in ['en', 'ne']:
                language = preferred_language

        request.LANGUAGE_CODE = language
        translation.activate(language)

        response = self.get_response(request)

        response.headers['Content-Language'] = language

        return response
