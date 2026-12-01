from django import forms
from django.utils import timezone

from accounts.forms import BootstrapFormMixin

from .models import Announcement


class AnnouncementForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Announcement
        fields = ["title", "body", "is_emergency", "expires_at"]
        labels = {
            "is_emergency": "This is an emergency alert",
            "expires_at": "Expires on (optional)",
        }
        help_texts = {"expires_at": "Leave this blank if the announcement should not expire."}
        widgets = {
            "body": forms.Textarea(attrs={"rows": 5}),
            "expires_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["expires_at"].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if len(title) < 3:
            raise forms.ValidationError("The title must be at least 3 characters long.")
        return title

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        if len(body) < 10:
            raise forms.ValidationError("The message must be at least 10 characters long.")
        return body

    def clean_expires_at(self):
        expires_at = self.cleaned_data.get("expires_at")
        if not expires_at:
            return None
        if self.instance.pk:  # BR-19: later than the posting date
            if expires_at <= self.instance.created_at:
                raise forms.ValidationError("The expiry date must be later than the date it was posted.")
        elif expires_at <= timezone.now():
            raise forms.ValidationError("The expiry date must be in the future.")
        return expires_at
