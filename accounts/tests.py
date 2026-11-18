import django
from django.test import TestCase
from django.urls import reverse

from unittest import skipIf

from .models import PatientProfile, TherapistProfile, User

PASSWORD = "Str0ng-pass-123"


def register_data(**overrides):
    data = {
        "role": "patient",
        "full_name": "Asha Rao",
        "username": "asha",
        "email": "asha@example.com",
        "password1": PASSWORD,
        "password2": PASSWORD,
    }
    data.update(overrides)
    return data


class PublicPagesTests(TestCase):
    def test_home_page_loads(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Recover at home")

    def test_navbar_shows_login_and_signup_for_anonymous(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, reverse("login"))
        self.assertContains(response, reverse("register"))

    def test_login_and_register_pages_load(self):
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)
        self.assertEqual(self.client.get(reverse("register")).status_code, 200)


class RegistrationTests(TestCase):
    def test_patient_registration_creates_user_and_profile(self):
        response = self.client.post(reverse("register"), register_data())
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)
        user = User.objects.get(username="asha")
        self.assertTrue(user.is_patient)
        self.assertTrue(PatientProfile.objects.filter(user=user, full_name="Asha Rao").exists())

    def test_therapist_registration_creates_therapist_profile(self):
        self.client.post(reverse("register"), register_data(role="therapist", username="dr_ravi", email="ravi@example.com"))
        user = User.objects.get(username="dr_ravi")
        self.assertTrue(user.is_therapist)
        self.assertTrue(TherapistProfile.objects.filter(user=user).exists())

    def test_duplicate_email_is_rejected(self):
        self.client.post(reverse("register"), register_data())
        self.client.logout()
        response = self.client.post(reverse("register"), register_data(username="other"))
        self.assertEqual(response.status_code, 200)  # form shown again with an error
        self.assertFalse(User.objects.filter(username="other").exists())

    def test_password_mismatch_is_rejected(self):
        response = self.client.post(reverse("register"), register_data(password2="different"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="asha").exists())

    def test_role_query_param_preselects_role(self):
        response = self.client.get(reverse("register") + "?role=therapist")
        self.assertEqual(response.context["form"].initial["role"], "therapist")


class LoginAndRoleTests(TestCase):
    def setUp(self):
        self.patient = User.objects.create_user("pat", "pat@example.com", PASSWORD, role="patient")
        self.therapist = User.objects.create_user("thera", "thera@example.com", PASSWORD, role="therapist")

    def test_login_works_and_redirects_by_role(self):
        response = self.client.post(reverse("login"), {"username": "pat", "password": PASSWORD})
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)
        self.assertRedirects(self.client.get(reverse("dashboard")), reverse("patient_dashboard"))

    def test_therapist_goes_to_therapist_dashboard(self):
        self.client.login(username="thera", password=PASSWORD)
        self.assertRedirects(self.client.get(reverse("dashboard")), reverse("therapist_dashboard"))

    def test_wrong_password_fails(self):
        response = self.client.post(reverse("login"), {"username": "pat", "password": "nope"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_anonymous_user_is_sent_to_login(self):
        response = self.client.get(reverse("patient_dashboard"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('patient_dashboard')}")

    def test_patient_cannot_open_therapist_dashboard(self):
        self.client.login(username="pat", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("therapist_dashboard")).status_code, 403)

    def test_therapist_cannot_open_patient_dashboard(self):
        self.client.login(username="thera", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("patient_dashboard")).status_code, 403)


    @skipIf(django.VERSION < (5, 0), "Django 4.2 still allows logout by GET")
    def test_logout_requires_post_and_logs_out(self):
        self.client.login(username="pat", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("home"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logged_in_user_is_redirected_away_from_login_page(self):
        self.client.login(username="pat", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("login")).status_code, 302)
