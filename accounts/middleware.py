from django.contrib.auth import logout
from django.utils import timezone


class AbsoluteSessionExpiryMiddleware:
    """End authenticated sessions 24 hours after login, even after later writes."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            started = request.session.get('login_started_at')
            now = timezone.now().timestamp()
            if started is None:
                request.session['login_started_at'] = now
                request.session.set_expiry(24 * 60 * 60)
            elif now - float(started) >= 24 * 60 * 60:
                from setlists.models import StageSession
                StageSession.objects.filter(owner=request.user, status=StageSession.Status.ACTIVE, login_session_key=request.session.session_key).update(status=StageSession.Status.ENDED, ended_at=timezone.now())
                logout(request)
        return self.get_response(request)
