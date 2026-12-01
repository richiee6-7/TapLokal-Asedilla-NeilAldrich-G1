from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import ListView

from accounts.mixins import ResidentRequiredMixin

from .models import Notification


class NotificationListView(ResidentRequiredMixin, ListView):
    template_name = "notifications/notification_list.html"
    context_object_name = "notifications"
    paginate_by = 15

    def get_queryset(self):
        # Residents only ever see their own notifications.
        return Notification.objects.filter(user=self.request.user)


class NotificationOpenView(ResidentRequiredMixin, View):
    """Mark one of the user's notifications as read, then go to what it is about."""

    http_method_names = ["post"]

    def post(self, request, pk):
        notification = get_object_or_404(Notification, pk=pk, user=request.user)
        if not notification.is_read:
            notification.is_read = True
            notification.save(update_fields=["is_read"])
        return redirect(notification.target_url)


class MarkAllReadView(ResidentRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request):
        updated = Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        if updated:
            messages.success(request, "All notifications were marked as read.")
        else:
            messages.info(request, "You have no unread notifications.")
        return redirect("notifications")
