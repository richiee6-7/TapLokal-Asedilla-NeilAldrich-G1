from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q


class FlexibleLoginBackend(ModelBackend):
    """Log in with username, email, or mobile number."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None
        User = get_user_model()
        # An exact username always wins; otherwise accept an email / mobile number
        # only when it identifies exactly one account.
        user = User.objects.filter(username=username).first()
        if user is None:
            matches = list(
                User.objects.filter(
                    Q(username__iexact=username) | Q(email__iexact=username)
                    | Q(mobile_number=username)
                )[:2]
            )
            user = matches[0] if len(matches) == 1 else None
        if user is None:
            User().set_password(password)  # keep timing similar for unknown logins
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
