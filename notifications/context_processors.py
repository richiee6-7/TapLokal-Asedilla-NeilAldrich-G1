def unread_notifications(request):
    """Unread count shown in the navbar for residents."""
    user = request.user
    if user.is_authenticated and user.role == "RESIDENT":
        return {"unread_notification_count": user.notifications.filter(is_read=False).count()}
    return {}
