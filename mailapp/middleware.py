"""
mailapp/middleware.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
SessionSecurityMiddleware — Inactivity Timeout

Every authenticated request records the current time in the session.
If the gap since the last request exceeds 15 minutes, the user is
logged out and redirected to the login page.

Server-restart logout is handled by serve.py (flushes the session
table on startup and shutdown), so that logic is not needed here.

Add to MIDDLEWARE in settings.py, AFTER SessionMiddleware
and AuthenticationMiddleware:

    'mailapp.middleware.SessionSecurityMiddleware',
"""

import time
import logging

from django.conf import settings
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger(__name__)

# 15-minute inactivity limit (must match SESSION_COOKIE_AGE in settings.py
# and IDLE_TIMEOUT_MS in base.js)
_INACTIVITY_TIMEOUT: int = getattr(settings, 'SESSION_COOKIE_AGE', 60 * 15)

_KEY_ACTIVE = '_last_activity'   # session key storing last request timestamp


class SessionSecurityMiddleware(MiddlewareMixin):
    """Log out authenticated users who have been idle too long."""

    def process_request(self, request):
        if not request.user.is_authenticated:
            return None

        now          = time.time()
        last_activity = request.session.get(_KEY_ACTIVE)

        if last_activity is not None:
            idle_seconds = now - last_activity
            if idle_seconds > _INACTIVITY_TIMEOUT:
                logger.info(
                    "Session expired for '%s': idle %.0f s (limit %d s).",
                    request.user.username, idle_seconds, _INACTIVITY_TIMEOUT,
                )
                logout(request)
                login_url = getattr(settings, 'LOGIN_URL', '/accounts/login/')
                return redirect(f"{login_url}?next={request.path}&reason=inactivity")

        # Stamp the time of this request
        request.session[_KEY_ACTIVE] = now
        return None