from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import CustomUser, ResidentProfile

User = get_user_model()


class StandardAccountFeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.resident = User.objects.create_user(
            username="resident",
            password="Valid-Test-Passphrase-981!",
            full_name="Test Resident",
            email="resident@example.test",
            mobile_number="09171111111",
            role=CustomUser.Role.RESIDENT,
        )
        ResidentProfile.objects.create(
            user=cls.resident, purok="Purok 1", street_address="1 Resident Street"
        )
        cls.staff = User.objects.create_user(
            username="staff",
            password="Valid-Test-Passphrase-981!",
            full_name="Test Staff",
            email="staff@example.test",
            mobile_number="09172222222",
            role=CustomUser.Role.STAFF,
        )

    def test_registration_creates_resident_profile(self):
        response = self.client.post(
            reverse("signup"),
            {
                "username": "newresident",
                "full_name": "New Resident",
                "email": "newresident@example.test",
                "mobile_number": "09173333333",
                "purok": "Purok 2",
                "street_address": "2 New Street",
                "password1": "Valid-Test-Passphrase-982!",
                "password2": "Valid-Test-Passphrase-982!",
            },
        )

        self.assertRedirects(response, reverse("feedback"))
        user = User.objects.get(username="newresident")
        self.assertEqual(user.role, CustomUser.Role.RESIDENT)
        self.assertTrue(user.check_password("Valid-Test-Passphrase-982!"))
        self.assertEqual(user.resident_profile.purok, "Purok 2")

    def test_login_accepts_email_and_redirects_to_role_dashboard(self):
        response = self.client.post(
            reverse("login"),
            {"username": self.resident.email, "password": "Valid-Test-Passphrase-981!"},
        )

        self.assertRedirects(
            response, reverse("dashboard"), fetch_redirect_response=False
        )
        self.assertEqual(
            int(self.client.session["_auth_user_id"]), self.resident.pk
        )

    def test_logout_is_post_only(self):
        self.client.force_login(self.resident)

        get_response = self.client.get(reverse("logout"))
        self.assertEqual(get_response.status_code, 405)
        self.assertTrue("_auth_user_id" in self.client.session)

        post_response = self.client.post(reverse("logout"))
        self.assertRedirects(post_response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_dashboard_redirects_by_user_role(self):
        self.client.force_login(self.resident)
        resident_response = self.client.get(reverse("dashboard"))
        self.assertRedirects(
            resident_response,
            reverse("resident_dashboard"),
            fetch_redirect_response=False,
        )

        self.client.force_login(self.staff)
        staff_response = self.client.get(reverse("dashboard"))
        self.assertRedirects(
            staff_response, reverse("admin_panel"), fetch_redirect_response=False
        )

    def test_profile_requires_login_and_updates_only_logged_in_user(self):
        anonymous_response = self.client.get(reverse("profile"))
        self.assertEqual(anonymous_response.status_code, 302)

        self.client.force_login(self.resident)
        response = self.client.post(
            reverse("profile"),
            {
                "full_name": "Updated Resident",
                "email": "updated-resident@example.test",
                "mobile_number": "09174444444",
                "purok": "Purok 3",
                "street_address": "3 Updated Street",
            },
        )

        self.assertRedirects(response, reverse("profile"))
        self.resident.refresh_from_db()
        self.assertEqual(self.resident.full_name, "Updated Resident")
        self.assertEqual(self.resident.resident_profile.purok, "Purok 3")
        self.assertEqual(User.objects.get(pk=self.staff.pk).email, self.staff.email)

    def test_profile_update_rejects_put(self):
        self.client.force_login(self.resident)

        response = self.client.put(
            reverse("profile"),
            data={"full_name": "Changed Name"},
        )

        self.assertEqual(response.status_code, 405)
        self.resident.refresh_from_db()
        self.assertEqual(self.resident.full_name, "Test Resident")


class IdentityCollisionTests(TestCase):
    """Login accepts username, email or mobile, so these must never collide."""

    @classmethod
    def setUpTestData(cls):
        cls.victim = User.objects.create_user(
            username="victim", password="test-password-123", full_name="Victim",
            email="victim@example.test", mobile_number="09170000001")

    def _signup_data(self, **over):
        data = {"username": "newuser", "full_name": "New User", "email": "new@example.test",
                "mobile_number": "09170000002", "purok": "1", "street_address": "Some Street 1",
                "password1": "Str0ng-pass-987", "password2": "Str0ng-pass-987"}
        data.update(over)
        return data

    def test_username_equal_to_someones_email_is_rejected(self):
        r = self.client.post("/accounts/signup/", self._signup_data(username="victim@example.test"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="victim@example.test").exists())

    def test_username_equal_to_someones_mobile_is_rejected(self):
        r = self.client.post("/accounts/signup/", self._signup_data(username="09170000001"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="09170000001").exists())

    def test_username_differing_only_in_case_is_rejected(self):
        r = self.client.post("/accounts/signup/", self._signup_data(username="VICTIM"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(User.objects.filter(username__iexact="victim").count(), 1)

    def test_email_equal_to_someones_username_is_rejected(self):
        User.objects.create_user(username="a@b.test", password="x" * 12, full_name="A",
                                 email="a2@example.test", mobile_number="09170000003")
        r = self.client.post("/accounts/signup/", self._signup_data(email="a@b.test"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(email="a@b.test").exists())

    def test_valid_signup_still_works(self):
        r = self.client.post("/accounts/signup/", self._signup_data())
        self.assertEqual(r.status_code, 302)
        self.assertTrue(User.objects.filter(username="newuser").exists())

    def test_login_by_username_email_and_mobile(self):
        from django.contrib.auth import authenticate
        for ident in ("victim", "VICTIM@example.test", "09170000001"):
            self.assertEqual(authenticate(username=ident, password="test-password-123"), self.victim)
        self.assertIsNone(authenticate(username="victim", password="wrong"))
        self.assertIsNone(authenticate(username="nobody", password="whatever"))

    def test_exact_username_beats_ambiguous_match(self):
        # Legacy data (e.g. made with createsuperuser) can still contain a clash.
        User.objects.create_user(username="Victim", password="other-pass-12345", full_name="V2",
                                 email="v2@example.test", mobile_number="09170000004")
        from django.contrib.auth import authenticate
        self.assertEqual(authenticate(username="victim", password="test-password-123"), self.victim)
        self.assertEqual(authenticate(username="Victim", password="other-pass-12345").username, "Victim")
