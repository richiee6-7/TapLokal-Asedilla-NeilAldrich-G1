from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("login/", RedirectView.as_view(pattern_name="login", permanent=False)),
    path("signup/", RedirectView.as_view(pattern_name="signup", permanent=False)),
    path("accounts/", include("accounts.urls")),
    path("", include("dashboard.urls")),
    path("", include("reports.urls")),
    path("", include("announcements.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
