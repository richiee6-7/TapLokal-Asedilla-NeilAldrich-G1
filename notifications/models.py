from django.conf import settings
from django.db import models
from django.db.models import Q
from django.urls import reverse


class Notification(models.Model):
    """`notifications` table from the SDD: in-app notifications for residents."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    announcement = models.ForeignKey(
        "announcements.Announcement", on_delete=models.CASCADE,
        null=True, blank=True, related_name="notifications",
    )
    history = models.ForeignKey(
        "reports.StatusHistory", on_delete=models.CASCADE,
        null=True, blank=True, related_name="notifications",
    )
    message = models.CharField(max_length=255)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notifications"
        ordering = ["-created_at"]
        constraints = [
            # BR-20: every notification comes from exactly one source
            models.CheckConstraint(
                condition=(
                    (Q(announcement__isnull=False) & Q(history__isnull=True))
                    | (Q(announcement__isnull=True) & Q(history__isnull=False))
                ),
                name="notifications_exactly_one_source",
            )
        ]

    @property
    def target_url(self):
        if self.history_id:
            return reverse("report_detail", args=[self.history.report_id])
        return reverse("announcements")

    def __str__(self):
        return f"{self.user_id}: {self.message}"
