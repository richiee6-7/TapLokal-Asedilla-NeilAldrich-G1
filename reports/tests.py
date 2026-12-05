from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from notifications.models import Notification

from .forms import HazardReportForm
from .models import HazardReport, HazardType, ReportStatus, StatusHistory
from taplokal.views import handler500

User = get_user_model()


class HazardReportHardeningTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.resident = User.objects.create_user(
            username="resident",
            password="test-password-123",
            full_name="Test Resident",
            email="resident@example.test",
            mobile_number="09170000001",
            role=User.Role.RESIDENT,
        )
        cls.other_resident = User.objects.create_user(
            username="other",
            password="test-password-123",
            full_name="Other Resident",
            email="other@example.test",
            mobile_number="09170000002",
            role=User.Role.RESIDENT,
        )
        cls.staff = User.objects.create_user(
            username="staff",
            password="test-password-123",
            full_name="Test Staff",
            email="staff@example.test",
            mobile_number="09170000003",
            role=User.Role.STAFF,
        )
        cls.hazard_type, _ = HazardType.objects.get_or_create(
            name="Test Flooding", defaults={"priority_level": 1}
        )

    def report_data(self, **overrides):
        return {
            "hazard_type": self.hazard_type.pk,
            "street_address": "12 Test Street",
            "description": "Flood water is blocking the street.",
            "latitude": "10.315700",
            "longitude": "123.885400",
            **overrides,
        }

    def create_report(self, **kwargs):
        return HazardReport.objects.create(
            reported_by=kwargs.pop("reported_by", self.resident),
            hazard_type=self.hazard_type,
            street_address="12 Test Street",
            description="Flood water is blocking the street.",
            latitude="10.315700",
            longitude="123.885400",
            **kwargs,
        )

    def test_valid_report_submission_creates_history_and_redirects(self):
        self.client.force_login(self.resident)

        response = self.client.post(
            reverse("report_create"), self.report_data(), follow=True
        )

        report = HazardReport.objects.get()
        self.assertEqual(response.status_code, 200)
        self.assertRedirects(response, reverse("report_detail", args=[report.pk]))
        self.assertEqual(report.reported_by, self.resident)
        self.assertEqual(report.status, ReportStatus.PENDING)
        self.assertTrue(
            StatusHistory.objects.filter(
                report=report, status=ReportStatus.PENDING, changed_by=self.resident
            ).exists()
        )

    def test_invalid_report_input_is_rejected_server_side(self):
        self.client.force_login(self.resident)

        response = self.client.post(
            reverse("report_create"),
            self.report_data(description="short", latitude="91"),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(HazardReport.objects.count(), 0)
        self.assertContains(response, "Please describe the hazard")
        self.assertContains(response, "latitude")

    def test_report_form_requires_a_location_pin(self):
        self.client.force_login(self.resident)

        response = self.client.post(
            reverse("report_create"),
            self.report_data(latitude="", longitude=""),
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(HazardReport.objects.count(), 0)
        self.assertContains(response, "Please pin the hazard location")

    def test_report_rejects_non_jpeg_or_png_photo(self):
        image_buffer = BytesIO()
        Image.new("RGB", (1, 1)).save(image_buffer, format="GIF")
        upload = SimpleUploadedFile(
            "hazard.gif", image_buffer.getvalue(), content_type="image/gif"
        )
        self.client.force_login(self.resident)
        data = self.report_data()
        data["photo"] = upload

        response = self.client.post(
            reverse("report_create"),
            data,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(HazardReport.objects.count(), 0)
        self.assertContains(response, "Upload a JPG or PNG image.")

    def test_report_post_is_csrf_protected(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.resident)

        response = client.post(reverse("report_create"), self.report_data())

        self.assertEqual(response.status_code, 403)
        self.assertEqual(HazardReport.objects.count(), 0)

    def test_report_creation_requires_login(self):
        response = self.client.get(reverse("report_create"))

        self.assertRedirects(
            response, f"{reverse('login')}?next={reverse('report_create')}"
        )

    def test_staff_cannot_use_resident_report_create_view(self):
        self.client.force_login(self.staff)

        response = self.client.get(reverse("report_create"))

        self.assertRedirects(
            response, reverse("dashboard"), fetch_redirect_response=False
        )
        self.assertEqual(HazardReport.objects.count(), 0)

    def test_resident_cannot_view_another_users_report(self):
        report = self.create_report(reported_by=self.other_resident)
        self.client.force_login(self.resident)

        response = self.client.get(reverse("report_detail", args=[report.pk]))

        self.assertEqual(response.status_code, 404)

    def test_resident_cannot_edit_another_users_report(self):
        report = self.create_report(reported_by=self.other_resident)
        self.client.force_login(self.resident)

        response = self.client.post(
            reverse("report_edit", args=[report.pk]), self.report_data()
        )

        self.assertEqual(response.status_code, 404)

    def test_resident_cannot_edit_report_after_review_starts(self):
        report = self.create_report(status=ReportStatus.IN_REVIEW)
        self.client.force_login(self.resident)

        response = self.client.post(
            reverse("report_edit", args=[report.pk]), self.report_data()
        )

        self.assertRedirects(response, reverse("report_detail", args=[report.pk]))
        report.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.IN_REVIEW)

    def test_legacy_casualty_data_is_preserved_but_not_editable_in_form(self):
        report = self.create_report(
            has_casualties=True, injured_count=2, deaths_count=1
        )
        form = HazardReportForm(instance=report)
        self.assertNotIn("has_casualties", form.fields)
        self.assertNotIn("injured_count", form.fields)
        self.assertNotIn("deaths_count", form.fields)

        self.client.force_login(self.resident)
        response = self.client.post(
            reverse("report_edit", args=[report.pk]),
            self.report_data(street_address="20 Updated Street"),
        )

        self.assertRedirects(response, reverse("report_detail", args=[report.pk]))
        report.refresh_from_db()
        self.assertEqual(report.injured_count, 2)
        self.assertEqual(report.deaths_count, 1)

    def test_report_update_rejects_put(self):
        report = self.create_report()
        self.client.force_login(self.resident)

        response = self.client.put(
            reverse("report_edit", args=[report.pk]),
            data=self.report_data(street_address="90 Changed Street"),
        )

        self.assertEqual(response.status_code, 405)
        report.refresh_from_db()
        self.assertEqual(report.street_address, "12 Test Street")

    def test_inactive_hazard_type_cannot_be_submitted_for_new_report(self):
        self.hazard_type.is_active = False
        self.hazard_type.save(update_fields=["is_active"])
        self.client.force_login(self.resident)

        response = self.client.post(
            reverse("report_create"), self.report_data()
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(HazardReport.objects.count(), 0)

    def test_staff_hazard_type_form_rejects_case_insensitive_duplicate(self):
        self.client.force_login(self.staff)

        response = self.client.post(
            reverse("hazard_type_create"),
            {
                "name": " test flooding ",
                "description": "A duplicate type",
                "priority_level": 1,
                "is_active": "on",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A hazard type with this name already exists.")
        self.assertEqual(HazardType.objects.filter(name__iexact="Test Flooding").count(), 1)

    def test_report_filter_rejects_reversed_date_range(self):
        self.client.force_login(self.resident)

        response = self.client.get(
            reverse("my_reports"),
            {"date_from": "2026-12-02", "date_to": "2026-12-01"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, "The end date must be on or after the start date."
        )

    def test_delete_is_confirmed_and_only_post_deletes(self):
        report = self.create_report()
        self.client.force_login(self.resident)

        confirmation = self.client.get(reverse("report_delete", args=[report.pk]))
        self.assertEqual(confirmation.status_code, 200)
        self.assertContains(confirmation, "Delete report")
        self.assertTrue(HazardReport.objects.filter(pk=report.pk).exists())

        response = self.client.post(reverse("report_delete", args=[report.pk]))
        self.assertRedirects(response, reverse("my_reports"))
        self.assertFalse(HazardReport.objects.filter(pk=report.pk).exists())

    def test_delete_rejects_delete_verb(self):
        report = self.create_report()
        self.client.force_login(self.resident)

        response = self.client.delete(reverse("report_delete", args=[report.pk]))

        self.assertEqual(response.status_code, 405)
        self.assertTrue(HazardReport.objects.filter(pk=report.pk).exists())

    def test_staff_can_advance_status_and_notification_is_atomic(self):
        report = self.create_report()
        self.client.force_login(self.staff)

        response = self.client.post(
            reverse("staff_report_detail", args=[report.pk]),
            {"status": ReportStatus.IN_REVIEW, "remarks": "Crew assigned"},
        )

        self.assertRedirects(
            response, reverse("staff_report_detail", args=[report.pk])
        )
        report.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.IN_REVIEW)
        self.assertIsNone(report.resolved_at)
        self.assertTrue(
            StatusHistory.objects.filter(
                report=report,
                status=ReportStatus.IN_REVIEW,
                changed_by=self.staff,
                remarks="Crew assigned",
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(user=self.resident, history__report=report).exists()
        )

    def test_staff_cannot_skip_status_workflow(self):
        report = self.create_report()
        self.client.force_login(self.staff)

        response = self.client.post(
            reverse("staff_report_detail", args=[report.pk]),
            {"status": ReportStatus.RESOLVED, "remarks": ""},
        )

        self.assertEqual(response.status_code, 200)
        report.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.PENDING)
        self.assertFalse(
            StatusHistory.objects.filter(report=report, status=ReportStatus.RESOLVED).exists()
        )

    def test_staff_can_resolve_report_after_review(self):
        report = self.create_report(status=ReportStatus.IN_REVIEW)
        self.client.force_login(self.staff)

        response = self.client.post(
            reverse("staff_report_detail", args=[report.pk]),
            {"status": ReportStatus.RESOLVED, "remarks": "Hazard cleared"},
        )

        self.assertRedirects(
            response, reverse("staff_report_detail", args=[report.pk])
        )
        report.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.RESOLVED)
        self.assertIsNotNone(report.resolved_at)

    def test_staff_always_has_status_choices(self):
        self.client.force_login(self.staff)
        expected = {
            ReportStatus.PENDING: {ReportStatus.IN_REVIEW},
            ReportStatus.IN_REVIEW: {ReportStatus.RESOLVED, ReportStatus.PENDING},
            ReportStatus.RESOLVED: {ReportStatus.IN_REVIEW},
        }
        for status, choices in expected.items():
            with self.subTest(status=status):
                report = self.create_report(
                    status=status,
                    resolved_at=timezone.now() if status == ReportStatus.RESOLVED else None,
                )
                response = self.client.get(reverse("staff_report_detail", args=[report.pk]))
                shown = {value for value, _ in response.context["form"].fields["status"].choices}
                self.assertEqual(shown, choices)
                self.assertContains(response, "Update status</button>")

    def test_staff_can_reopen_resolved_report(self):
        report = self.create_report(status=ReportStatus.RESOLVED, resolved_at=timezone.now())
        self.client.force_login(self.staff)

        response = self.client.post(
            reverse("staff_report_detail", args=[report.pk]),
            {"status": ReportStatus.IN_REVIEW, "remarks": "Hazard came back"},
        )

        self.assertRedirects(response, reverse("staff_report_detail", args=[report.pk]))
        report.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.IN_REVIEW)
        self.assertIsNone(report.resolved_at)
        self.assertTrue(
            StatusHistory.objects.filter(
                report=report, status=ReportStatus.IN_REVIEW, changed_by=self.staff
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(user=self.resident, history__report=report).exists()
        )

    def test_staff_can_move_review_back_to_pending(self):
        report = self.create_report(status=ReportStatus.IN_REVIEW)
        self.client.force_login(self.staff)

        self.client.post(
            reverse("staff_report_detail", args=[report.pk]),
            {"status": ReportStatus.PENDING, "remarks": "Marked by mistake"},
        )

        report.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.PENDING)
        self.assertIsNone(report.resolved_at)

    def test_resolved_report_cannot_jump_straight_to_pending(self):
        report = self.create_report(status=ReportStatus.RESOLVED, resolved_at=timezone.now())
        self.client.force_login(self.staff)

        response = self.client.post(
            reverse("staff_report_detail", args=[report.pk]),
            {"status": ReportStatus.PENDING, "remarks": ""},
        )

        self.assertEqual(response.status_code, 200)
        report.refresh_from_db()
        self.assertEqual(report.status, ReportStatus.RESOLVED)
        self.assertIsNotNone(report.resolved_at)

    def test_invalid_report_id_returns_not_found(self):
        self.client.force_login(self.resident)

        response = self.client.get(reverse("report_detail", args=[999999]))

        self.assertEqual(response.status_code, 404)

    @override_settings(DEBUG=False)
    def test_unknown_url_uses_custom_not_found_page(self):
        response = self.client.get("/not-a-real-page/")

        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Page not found", status_code=404)

    def test_server_error_handler_returns_custom_page(self):
        response = handler500(RequestFactory().get("/"))

        self.assertEqual(response.status_code, 500)
        self.assertContains(response, "Something went wrong", status_code=500)


class ReportPhotoAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        mk = lambda n, role: User.objects.create_user(
            username=n, password="test-password-123", full_name=n.title(),
            email=f"{n}@example.test", mobile_number=f"0917000{abs(hash(n)) % 10000:04d}", role=role)
        cls.owner = mk("owner", User.Role.RESIDENT)
        cls.other = mk("intruder", User.Role.RESIDENT)
        cls.staff = mk("staffer", User.Role.STAFF)
        cls.htype = HazardType.objects.create(name="Photo Test Hazard")

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self._override = override_settings(MEDIA_ROOT=self._tmp.name)
        self._override.enable()
        buf = BytesIO()
        Image.new("RGB", (10, 10), "red").save(buf, "PNG")
        self.report = HazardReport.objects.create(
            reported_by=self.owner, hazard_type=self.htype, description="A hazard here",
            street_address="123 Test St", latitude=10.3, longitude=123.9,
            photo=SimpleUploadedFile("secret.png", buf.getvalue(), content_type="image/png"))
        self.url = reverse("report_photo", args=[self.report.pk])

    def tearDown(self):
        self._override.disable()
        self._tmp.cleanup()

    def test_anonymous_is_redirected_to_login(self):
        r = Client().get(self.url)
        self.assertEqual(r.status_code, 302)
        self.assertIn("login", r["Location"])

    def test_owner_can_view(self):
        c = Client(); c.force_login(self.owner)
        r = c.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.assertEqual(r["Content-Type"], "image/png")
        r.close()

    def test_staff_can_view(self):
        c = Client(); c.force_login(self.staff)
        r = c.get(self.url)
        self.assertEqual(r.status_code, 200)
        r.close()

    def test_other_resident_gets_404(self):
        c = Client(); c.force_login(self.other)
        self.assertEqual(c.get(self.url).status_code, 404)

    def test_no_public_media_route(self):
        self.assertEqual(Client().get("/media/" + self.report.photo.name).status_code, 404)

    def test_uploaded_name_is_random_with_real_extension(self):
        buf = BytesIO()
        Image.new("RGB", (10, 10), "blue").save(buf, "PNG")
        upload = SimpleUploadedFile("../../evil.jpeg", buf.getvalue(), content_type="image/png")
        form = HazardReportForm(
            {"hazard_type": self.htype.pk, "street_address": "456 Test Street",
             "description": "Long enough description", "latitude": "10.3", "longitude": "123.9"},
            {"photo": upload})
        self.assertTrue(form.is_valid(), form.errors)
        name = form.cleaned_data["photo"].name
        self.assertRegex(name, r"^[0-9a-f]{32}\.png$")

    def test_replacing_photo_deletes_old_file(self):
        import os
        old_path = self.report.photo.path
        self.assertTrue(os.path.exists(old_path))
        buf = BytesIO()
        Image.new("RGB", (10, 10), "green").save(buf, "PNG")
        c = Client(); c.force_login(self.owner)
        with self.captureOnCommitCallbacks(execute=True):
            r = c.post(reverse("report_edit", args=[self.report.pk]), {
                "hazard_type": self.htype.pk, "street_address": "123 Test St",
                "description": "A hazard here", "latitude": "10.3", "longitude": "123.9",
                "photo": SimpleUploadedFile("new.png", buf.getvalue(), content_type="image/png"),
            })
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["form"].errors)
        self.report.refresh_from_db()
        self.assertNotEqual(self.report.photo.path, old_path)
        self.assertFalse(os.path.exists(old_path))
