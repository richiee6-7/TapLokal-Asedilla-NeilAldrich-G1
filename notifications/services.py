from accounts.models import CustomUser

from .models import Notification


def notify_new_announcement(announcement):
    """Notify every active resident about a new announcement. Returns the count."""
    prefix = "Emergency alert" if announcement.is_emergency else "New announcement"
    message = f"{prefix}: {announcement.title}"[:255]
    residents = CustomUser.objects.filter(role=CustomUser.Role.RESIDENT, is_active=True)
    Notification.objects.bulk_create(
        [Notification(user=resident, announcement=announcement, message=message)
         for resident in residents]
    )
    return residents.count()


def notify_status_change(history):
    """Tell the resident who filed a report that its status changed."""
    report = history.report
    return Notification.objects.create(
        user=report.reported_by,
        history=history,
        message=(f"Your report #{report.pk} ({report.hazard_type.name}) "
                 f"is now {history.get_status_display()}.")[:255],
    )
