from django import forms

from accounts.forms import BootstrapFormMixin

from .models import HazardType, ReportStatus


class StatusUpdateForm(BootstrapFormMixin, forms.Form):
    status = forms.ChoiceField(label="New status")
    remarks = forms.CharField(
        required=False, max_length=255, label="Remarks (optional)",
        widget=forms.TextInput(attrs={"placeholder": "e.g. Crew dispatched to the site"}),
    )

    def __init__(self, *args, report, **kwargs):
        super().__init__(*args, **kwargs)
        self.report = report
        # Reports move forward one step at a time (no skipping Pending -> Resolved).
        # Staff can also step back one status to correct a mistake, so the choices
        # never run out (a Resolved report can be reopened to In Review).
        allowed = {
            ReportStatus.PENDING: [ReportStatus.IN_REVIEW],
            ReportStatus.IN_REVIEW: [ReportStatus.RESOLVED, ReportStatus.PENDING],
            ReportStatus.RESOLVED: [ReportStatus.IN_REVIEW],
        }.get(report.status, [])
        self.fields["status"].choices = [
            (value, label) for value, label in ReportStatus.choices if value in allowed
        ]


class HazardTypeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = HazardType
        fields = ["name", "description", "priority_level", "is_active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}
        labels = {"is_active": "Active (can be selected in new reports)"}

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise forms.ValidationError("Enter a hazard type name.")
        if HazardType.objects.filter(name__iexact=name).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("A hazard type with this name already exists.")
        return name
