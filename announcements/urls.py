from django.urls import path

from . import views

urlpatterns = [
    path("announcements/", views.CurrentAnnouncementListView.as_view(), name="announcements"),
    path("admin-panel/announcements/", views.StaffAnnouncementListView.as_view(), name="staff_announcements"),
    path("admin-panel/announcements/new/", views.AnnouncementCreateView.as_view(), name="announcement_create"),
    path("admin-panel/announcements/<int:pk>/edit/", views.AnnouncementUpdateView.as_view(), name="announcement_edit"),
    path("admin-panel/announcements/<int:pk>/delete/", views.AnnouncementDeleteView.as_view(), name="announcement_delete"),
]
