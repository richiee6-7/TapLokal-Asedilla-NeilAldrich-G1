from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


class AnnouncementQuerySet(models.QuerySet):
    def current(self):
        """Announcements that have not expired yet."""
        return self.filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()))


class Announcement(models.Model):
    """`announcements` table from the SDD."""

    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="announcements"
    )
    title = models.CharField(max_length=150)
    body = models.TextField()
    is_emergency = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    objects = AnnouncementQuerySet.as_manager()

    class Meta:
        db_table = "announcements"
        ordering = ["-created_at"]
        constraints = [
            # BR-19: an expiry date, if set, must be later than the creation date
            models.CheckConstraint(
                condition=Q(expires_at__isnull=True) | Q(expires_at__gt=F("created_at")),
                name="announcements_expiry_after_creation",
            )
        ]

    @property
    def is_current(self):
        return self.expires_at is None or self.expires_at > timezone.now()

    def __str__(self):
        return self.title
