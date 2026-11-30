"""End-to-end tests for the main workflow: library -> plan -> log -> adherence -> appointments."""
from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import PatientProfile, TherapistProfile, User
from appointments.models import Appointment
from exercises.models import Exercise
from plans.models import Plan, PlanExercise
from tracking.models import ProgressLog

PASSWORD = "Str0ng-pass-123"


def make_user(username, role, profile_model):
    user = User.objects.create_user(username=username, password=PASSWORD, role=role, email=f"{username}@example.com")
    profile_model.objects.create(user=user, full_name=username.title())
    return user


class BaseCase(TestCase):
    def setUp(self):
        self.therapist = make_user("meera", User.Role.THERAPIST, TherapistProfile)
        self.patient = make_user("ravi", User.Role.PATIENT, PatientProfile)
        self.other_patient = make_user("anita", User.Role.PATIENT, PatientProfile)
        self.exercise = Exercise.objects.create(
            name="Shoulder raises", body_area="shoulder", difficulty="easy", description="Raise the arms."
        )
        today = date.today()
        self.plan = Plan.objects.create(
            therapist=self.therapist.therapist_profile,
            patient=self.patient.patient_profile,
            title="Shoulder recovery",
            start_date=today - timedelta(days=6),  # 7 days elapsed including today
            end_date=today + timedelta(days=14),
        )
        self.item = PlanExercise.objects.create(plan=self.plan, exercise=self.exercise, sets=3, reps=10, days_per_week=7)

    def login(self, user):
        self.client.login(username=user.username, password=PASSWORD)


class ExerciseLibraryTests(BaseCase):
    def test_login_required(self):
        self.assertEqual(self.client.get(reverse("exercise_list")).status_code, 302)

    def test_patient_can_browse_and_search(self):
        Exercise.objects.create(name="Bridge", body_area="back", difficulty="moderate", description="Lift hips.")
        self.login(self.patient)
        response = self.client.get(reverse("exercise_list"), {"q": "bridge"})
        self.assertContains(response, "Bridge")
        self.assertNotContains(response, "Shoulder raises")
        response = self.client.get(reverse("exercise_list"), {"area": "shoulder"})
        self.assertContains(response, "Shoulder raises")

    def test_patient_cannot_create_exercise(self):
        self.login(self.patient)
        self.assertEqual(self.client.get(reverse("exercise_create")).status_code, 403)

    def test_therapist_can_create_edit_delete(self):
        self.login(self.therapist)
        data = {"name": "Chin tucks", "body_area": "neck", "difficulty": "easy", "description": "Tuck the chin.", "instructions": "", "video_url": ""}
        self.client.post(reverse("exercise_create"), data)
        ex = Exercise.objects.get(name="Chin tucks")
        self.assertEqual(ex.created_by, self.therapist)
        self.client.post(reverse("exercise_edit", args=[ex.pk]), {**data, "difficulty": "hard"})
        ex.refresh_from_db()
        self.assertEqual(ex.difficulty, "hard")
        self.client.post(reverse("exercise_delete", args=[ex.pk]))
        self.assertFalse(Exercise.objects.filter(pk=ex.pk).exists())

    def test_exercise_in_plan_cannot_be_deleted(self):
        self.login(self.therapist)
        self.client.post(reverse("exercise_delete", args=[self.exercise.pk]))
        self.assertTrue(Exercise.objects.filter(pk=self.exercise.pk).exists())


class PlanTests(BaseCase):
    def plan_post(self, **overrides):
        today = date.today()
        data = {
            "patient": self.other_patient.patient_profile.pk,
            "title": "Back care",
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=14)).isoformat(),
            "notes": "",
            "items-TOTAL_FORMS": "2", "items-INITIAL_FORMS": "0", "items-MIN_NUM_FORMS": "1", "items-MAX_NUM_FORMS": "1000",
            "items-0-exercise": self.exercise.pk, "items-0-sets": "3", "items-0-reps": "10", "items-0-days_per_week": "5", "items-0-notes": "",
            "items-1-exercise": "", "items-1-sets": "3", "items-1-reps": "10", "items-1-days_per_week": "7", "items-1-notes": "",
        }
        data.update(overrides)
        return data

    def test_therapist_creates_plan_with_exercises(self):
        self.login(self.therapist)
        response = self.client.post(reverse("plan_create"), self.plan_post())
        plan = Plan.objects.get(title="Back care")
        self.assertRedirects(response, reverse("plan_detail", args=[plan.pk]))
        self.assertEqual(plan.therapist, self.therapist.therapist_profile)
        self.assertEqual(plan.items.count(), 1)

    def test_plan_needs_at_least_one_exercise(self):
        self.login(self.therapist)
        response = self.client.post(reverse("plan_create"), self.plan_post(**{"items-0-exercise": ""}))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Plan.objects.filter(title="Back care").exists())

    def test_end_date_before_start_is_rejected(self):
        self.login(self.therapist)
        past = (date.today() - timedelta(days=3)).isoformat()
        self.client.post(reverse("plan_create"), self.plan_post(end_date=past))
        self.assertFalse(Plan.objects.filter(title="Back care").exists())

    def test_patient_cannot_create_plan(self):
        self.login(self.patient)
        self.assertEqual(self.client.get(reverse("plan_create")).status_code, 403)

    def test_plan_visible_only_to_its_patient_and_therapist(self):
        url = reverse("plan_detail", args=[self.plan.pk])
        self.login(self.other_patient)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.logout()
        self.login(self.patient)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.logout()
        self.login(self.therapist)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_other_therapist_cannot_see_plan(self):
        other = make_user("kiran", User.Role.THERAPIST, TherapistProfile)
        self.login(other)
        self.assertEqual(self.client.get(reverse("plan_detail", args=[self.plan.pk])).status_code, 404)

    def test_plan_lists_are_scoped(self):
        self.login(self.other_patient)
        self.assertNotContains(self.client.get(reverse("plan_list")), "Shoulder recovery")
        self.client.logout()
        self.login(self.patient)
        self.assertContains(self.client.get(reverse("plan_list")), "Shoulder recovery")


class ProgressAndAdherenceTests(BaseCase):
    def log_url(self):
        return reverse("log_exercise", args=[self.item.id])

    def post_log(self, **overrides):
        data = {f"i{self.item.id}-completed": "on", f"i{self.item.id}-pain_level": "3", f"i{self.item.id}-notes": "ok"}
        data.update(overrides)
        return self.client.post(self.log_url(), data)

    def test_patient_logs_today_and_can_update(self):
        self.login(self.patient)
        self.post_log()
        log = ProgressLog.objects.get()
        self.assertEqual((log.date, log.pain_level, log.completed), (date.today(), 3, True))
        self.post_log(**{f"i{self.item.id}-pain_level": "6"})
        self.assertEqual(ProgressLog.objects.count(), 1)  # updated, not duplicated
        self.assertEqual(ProgressLog.objects.get().pain_level, 6)

    def test_pain_level_validated(self):
        self.login(self.patient)
        self.post_log(**{f"i{self.item.id}-pain_level": "11"})
        self.assertEqual(ProgressLog.objects.count(), 0)

    def test_unticked_box_records_skipped(self):
        self.login(self.patient)
        self.client.post(self.log_url(), {f"i{self.item.id}-pain_level": "2", f"i{self.item.id}-notes": ""})
        self.assertFalse(ProgressLog.objects.get().completed)

    def test_therapist_and_other_patient_cannot_log(self):
        for user, code in ((self.therapist, 403), (self.other_patient, 404)):
            self.client.logout()
            self.login(user)
            self.assertEqual(self.post_log().status_code, code)
        self.assertEqual(ProgressLog.objects.count(), 0)

    def test_cannot_log_on_finished_plan(self):
        self.plan.is_active = False
        self.plan.save()
        self.login(self.patient)
        self.post_log()
        self.assertEqual(ProgressLog.objects.count(), 0)

    def test_get_not_allowed_for_logging(self):
        self.login(self.patient)
        self.assertEqual(self.client.get(self.log_url()).status_code, 405)

    def test_adherence_index_formula(self):
        # 7 days elapsed, 7 days/week -> 7 sessions expected
        self.assertEqual(self.plan.expected_sessions(), 7)
        self.assertEqual(self.plan.adherence(), 0)
        for back in range(0, 3):
            ProgressLog.objects.create(plan_exercise=self.item, date=date.today() - timedelta(days=back), completed=True)
        ProgressLog.objects.create(plan_exercise=self.item, date=date.today() - timedelta(days=3), completed=False)
        self.assertEqual(self.plan.completed_sessions(), 3)  # skipped days don't count
        self.assertEqual(self.plan.adherence(), round(100 * 3 / 7))

    def test_adherence_capped_at_100_and_none_before_start(self):
        for back in range(0, 7):
            ProgressLog.objects.create(plan_exercise=self.item, date=date.today() - timedelta(days=back))
        self.assertEqual(self.plan.adherence(), 100)
        future = Plan.objects.create(
            therapist=self.therapist.therapist_profile, patient=self.patient.patient_profile, title="Later",
            start_date=date.today() + timedelta(days=5), end_date=date.today() + timedelta(days=30),
        )
        PlanExercise.objects.create(plan=future, exercise=self.exercise)
        self.assertIsNone(future.adherence())

    def test_progress_page_and_dashboards(self):
        self.login(self.patient)
        self.post_log()
        self.assertContains(self.client.get(reverse("my_progress")), "Shoulder raises")
        response = self.client.get(reverse("patient_dashboard"))
        self.assertContains(response, "Shoulder raises")
        self.assertEqual(response.context["done_today"], 1)
        self.client.logout()
        self.login(self.therapist)
        response = self.client.get(reverse("therapist_dashboard"))
        self.assertContains(response, "Shoulder recovery")
        self.assertEqual(response.context["patient_count"], 1)
        self.assertEqual(self.client.get(reverse("my_progress")).status_code, 403)


class AppointmentTests(BaseCase):
    def future(self, days=2):
        return (timezone.localtime() + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M")

    def request_appt(self, when=None):
        return self.client.post(
            reverse("appointment_request"),
            {"therapist": self.therapist.therapist_profile.pk, "scheduled_at": when or self.future(), "reason": "Check-in"},
        )

    def test_patient_requests_appointment(self):
        self.login(self.patient)
        self.request_appt()
        appt = Appointment.objects.get()
        self.assertEqual((appt.status, appt.patient), ("requested", self.patient.patient_profile))

    def test_past_time_rejected(self):
        self.login(self.patient)
        self.request_appt(self.future(-1))
        self.assertEqual(Appointment.objects.count(), 0)

    def test_therapist_confirms_with_link_and_completes(self):
        self.login(self.patient)
        self.request_appt()
        appt = Appointment.objects.get()
        self.client.logout()
        self.login(self.therapist)
        self.client.post(reverse("appointment_confirm", args=[appt.pk]), {"meeting_link": "https://meet.example.com/x"})
        appt.refresh_from_db()
        self.assertEqual((appt.status, appt.meeting_link), ("confirmed", "https://meet.example.com/x"))
        self.assertContains(self.client.get(reverse("appointment_list")), "Join video call")
        self.client.post(reverse("appointment_complete", args=[appt.pk]))
        appt.refresh_from_db()
        self.assertEqual(appt.status, "completed")

    def test_invalid_link_rejected(self):
        appt = Appointment.objects.create(
            patient=self.patient.patient_profile, therapist=self.therapist.therapist_profile, scheduled_at=timezone.now() + timedelta(days=1)
        )
        self.login(self.therapist)
        self.client.post(reverse("appointment_confirm", args=[appt.pk]), {"meeting_link": "not a url"})
        appt.refresh_from_db()
        self.assertEqual(appt.status, "requested")

    def test_cancel_and_ownership(self):
        appt = Appointment.objects.create(
            patient=self.patient.patient_profile, therapist=self.therapist.therapist_profile, scheduled_at=timezone.now() + timedelta(days=1)
        )
        self.login(self.other_patient)
        self.assertEqual(self.client.post(reverse("appointment_cancel", args=[appt.pk])).status_code, 404)
        self.client.logout()
        self.login(self.patient)
        self.client.post(reverse("appointment_cancel", args=[appt.pk]))
        appt.refresh_from_db()
        self.assertEqual(appt.status, "cancelled")

    def test_patient_cannot_confirm(self):
        appt = Appointment.objects.create(
            patient=self.patient.patient_profile, therapist=self.therapist.therapist_profile, scheduled_at=timezone.now() + timedelta(days=1)
        )
        self.login(self.patient)
        self.assertEqual(self.client.post(reverse("appointment_confirm", args=[appt.pk]), {}).status_code, 403)


class PageSmokeTests(BaseCase):
    """Every page renders (no template errors) for the roles that may open it."""

    def test_all_pages_render(self):
        pages = [
            ("exercise_list", []), ("exercise_detail", [self.exercise.pk]), ("plan_list", []),
            ("plan_detail", [self.plan.pk]), ("appointment_list", []), ("dashboard", []),
        ]
        for user in (self.patient, self.therapist):
            self.client.logout()
            self.login(user)
            for name, args in pages:
                response = self.client.get(reverse(name, args=args), follow=True)
                self.assertEqual(response.status_code, 200, f"{name} as {user.role}")
        self.login(self.therapist)
        for name, args in (("exercise_create", []), ("exercise_edit", [self.exercise.pk]), ("plan_create", []), ("plan_edit", [self.plan.pk])):
            self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200, name)
        self.client.logout()
        self.login(self.patient)
        for name in ("appointment_request", "my_progress"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
