from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

urlpatterns = [
    path("accounts/", include("accounts.urls")),
    path("", include("dashboard.urls")),
    path("", include("reports.urls")),
    path("", include("announcements.urls")),
    path("", include("notifications.urls")),
]

handler404 = "taplokal.views.handler404"
handler500 = "taplokal.views.handler500"

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
