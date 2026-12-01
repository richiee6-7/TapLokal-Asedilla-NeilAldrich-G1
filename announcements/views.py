from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from accounts.mixins import ResidentRequiredMixin, StaffRequiredMixin

from .forms import AnnouncementForm
from notifications.services import notify_new_announcement

from .models import Announcement


class CurrentAnnouncementListView(ResidentRequiredMixin, ListView):
    """Residents see announcements that have not expired; emergencies come first."""

    template_name = "announcements/announcement_list.html"
    context_object_name = "announcements"
    paginate_by = 10

    def get_queryset(self):
        return (Announcement.objects.current().select_related("posted_by")
                .order_by("-is_emergency", "-created_at"))


class StaffAnnouncementListView(StaffRequiredMixin, ListView):
    template_name = "announcements/manage_list.html"
    context_object_name = "announcements"
    paginate_by = 10

    def get_queryset(self):
        qs = Announcement.objects.select_related("posted_by")
        self.q = self.request.GET.get("q", "").strip()
        if self.q:
            qs = qs.filter(Q(title__icontains=self.q) | Q(body__icontains=self.q))
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["q"] = self.q
        return context


class AnnouncementCreateView(StaffRequiredMixin, CreateView):
    form_class = AnnouncementForm
    template_name = "announcements/announcement_form.html"
    success_url = reverse_lazy("staff_announcements")

    def form_valid(self, form):
        form.instance.posted_by = self.request.user
        with transaction.atomic():
            response = super().form_valid(form)
            notified = notify_new_announcement(self.object)
        messages.success(
            self.request,
            f"The announcement was posted and {notified} resident{'s' if notified != 1 else ''} notified.",
        )
        return response

    def form_invalid(self, form):
        messages.error(self.request, "The announcement was not posted. Please fix the errors below.")
        return super().form_invalid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = "Post an announcement"
        return context


class AnnouncementUpdateView(StaffRequiredMixin, UpdateView):
    model = Announcement
    form_class = AnnouncementForm
    template_name = "announcements/announcement_form.html"
    success_url = reverse_lazy("staff_announcements")

    def form_valid(self, form):
        messages.success(self.request, "The announcement was updated.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "The announcement was not updated. Please fix the errors below.")
        return super().form_invalid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page_title"] = "Edit announcement"
        return context


class AnnouncementDeleteView(StaffRequiredMixin, DeleteView):
    model = Announcement
    template_name = "announcements/announcement_confirm_delete.html"
    context_object_name = "announcement"
    success_url = reverse_lazy("staff_announcements")

    def form_valid(self, form):
        messages.success(self.request, "The announcement was deleted.")
        return super().form_valid(form)
