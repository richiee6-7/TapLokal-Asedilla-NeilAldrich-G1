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
