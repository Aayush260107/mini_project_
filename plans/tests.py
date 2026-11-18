from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.testing import PASSWORD, make_exercise, make_patient, make_plan, make_therapist

from .models import Plan, PlanExercise


def plan_post(patient, rows, **overrides):
    """POST data for the plan form. `rows` is a list of dicts: exercise (id), sets, reps, notes, id, DELETE."""
    today = timezone.localdate()
    data = {
        "patient": patient.pk,
        "title": "Knee recovery",
        "notes": "Go slowly",
        "status": "active",  # only used by the edit form; the create form has no status field
        "start_date": today.isoformat(),
        "end_date": (today + timedelta(days=13)).isoformat(),
        "items-TOTAL_FORMS": len(rows),
        "items-INITIAL_FORMS": sum(1 for r in rows if r.get("id")),
        "items-MIN_NUM_FORMS": 1,
        "items-MAX_NUM_FORMS": 1000,
    }
    for i, row in enumerate(rows):
        data[f"items-{i}-exercise"] = row["exercise"]
        data[f"items-{i}-sets"] = row.get("sets", 3)
        data[f"items-{i}-reps"] = row.get("reps", 10)
        data[f"items-{i}-notes"] = row.get("notes", "")
        if row.get("id"):
            data[f"items-{i}-id"] = row["id"]
            data[f"items-{i}-plan"] = row["plan"]
        if row.get("DELETE"):
            data[f"items-{i}-DELETE"] = "on"
    data.update(overrides)
    return data


class PlanModelTests(TestCase):
    def setUp(self):
        self.patient = make_patient()
        self.therapist = make_therapist()
        self.exercise = make_exercise(created_by=self.therapist)

    def test_state_upcoming_active_ended(self):
        upcoming, _ = make_plan(self.patient, self.therapist, start_offset=3)
        active, _ = make_plan(self.patient, self.therapist, start_offset=-2)
        ended, _ = make_plan(self.patient, self.therapist, start_offset=-20, length=5)
        self.assertEqual([upcoming.state, active.state, ended.state], ["upcoming", "active", "ended"])

    def test_current_only_returns_running_active_plans(self):
        running, _ = make_plan(self.patient, self.therapist, start_offset=-2)
        make_plan(self.patient, self.therapist, start_offset=3)
        make_plan(self.patient, self.therapist, start_offset=-2, status=Plan.Status.COMPLETED)
        self.assertEqual(list(Plan.objects.current()), [running])

    def test_completing_early_ends_the_plan_today(self):
        plan, _ = make_plan(self.patient, self.therapist, start_offset=-3, length=14)
        plan.status = Plan.Status.COMPLETED
        plan.save()
        plan.refresh_from_db()
        self.assertEqual(plan.end_date, timezone.localdate())

    def test_database_rejects_end_before_start(self):
        today = timezone.localdate()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Plan.objects.create(
                title="Bad", patient=self.patient, therapist=self.therapist,
                start_date=today, end_date=today - timedelta(days=1),
            )

    def test_exercise_can_only_appear_once_per_plan(self):
        plan, _ = make_plan(self.patient, self.therapist, [self.exercise])
        with self.assertRaises(IntegrityError), transaction.atomic():
            PlanExercise.objects.create(plan=plan, exercise=self.exercise)

    def test_exercise_used_in_a_plan_cannot_be_deleted(self):
        from django.db.models import ProtectedError

        make_plan(self.patient, self.therapist, [self.exercise])
        with self.assertRaises(ProtectedError):
            self.exercise.delete()


class PlanCreateTests(TestCase):
    def setUp(self):
        self.therapist = make_therapist()
        self.patient = make_patient()
        self.e1 = make_exercise("Quad sets", created_by=self.therapist)
        self.e2 = make_exercise("Heel slides", created_by=self.therapist)
        self.client.login(username="meera", password=PASSWORD)

    def test_form_page_loads_with_prefilled_patient_and_dates(self):
        response = self.client.get(reverse("plan_create"), {"patient": self.patient.pk})
        self.assertContains(response, "Choose an exercise")
        self.assertContains(response, f'value="{self.patient.pk}" selected')
        self.assertContains(response, "__prefix__")  # the blank row used by the add button

    def test_create_plan_with_two_exercises(self):
        data = plan_post(self.patient, [{"exercise": self.e1.pk}, {"exercise": self.e2.pk, "sets": 2, "reps": 15}])
        response = self.client.post(reverse("plan_create"), data)
        plan = Plan.objects.get()
        self.assertRedirects(response, reverse("plan_detail", args=[plan.pk]))
        self.assertEqual((plan.patient, plan.therapist), (self.patient, self.therapist))
        self.assertEqual(plan.items.count(), 2)
        self.assertEqual(plan.items.get(exercise=self.e2).prescription, "2 x 15")
        self.assertEqual(plan.items.first().added_on, timezone.localdate())

    def test_at_least_one_exercise_is_required(self):
        response = self.client.post(reverse("plan_create"), plan_post(self.patient, [{"exercise": ""}]))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Plan.objects.exists())

    def test_blank_extra_rows_are_ignored(self):
        data = plan_post(self.patient, [{"exercise": self.e1.pk}, {"exercise": "", "sets": 3, "reps": 10}])
        self.client.post(reverse("plan_create"), data)
        self.assertEqual(Plan.objects.get().items.count(), 1)

    def test_same_exercise_twice_is_rejected(self):
        data = plan_post(self.patient, [{"exercise": self.e1.pk}, {"exercise": self.e1.pk}])
        response = self.client.post(reverse("plan_create"), data)
        self.assertContains(response, "is in the plan twice")
        self.assertFalse(Plan.objects.exists())

    def test_sets_and_reps_limits(self):
        data = plan_post(self.patient, [{"exercise": self.e1.pk, "sets": 0, "reps": 500}])
        self.assertEqual(self.client.post(reverse("plan_create"), data).status_code, 200)
        self.assertFalse(Plan.objects.exists())

    def test_end_before_start_is_rejected(self):
        today = timezone.localdate()
        data = plan_post(self.patient, [{"exercise": self.e1.pk}], end_date=(today - timedelta(days=1)).isoformat())
        response = self.client.post(reverse("plan_create"), data)
        self.assertContains(response, "cannot be before the start date")
        self.assertFalse(Plan.objects.exists())

    def test_start_in_the_past_is_rejected_on_create(self):
        data = plan_post(self.patient, [{"exercise": self.e1.pk}], start_date=(timezone.localdate() - timedelta(days=1)).isoformat())
        self.assertContains(self.client.post(reverse("plan_create"), data), "cannot be in the past")

    def test_archived_exercises_are_not_offered_for_new_rows(self):
        make_exercise("Retired move", created_by=self.therapist, is_active=False)
        self.assertNotContains(self.client.get(reverse("plan_create")), "Retired move")

    def test_cannot_assign_to_a_therapist_account(self):
        other = make_therapist("ravi", "Dr. Ravi")
        response = self.client.post(reverse("plan_create"), plan_post(other, [{"exercise": self.e1.pk}]))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Plan.objects.exists())

    def test_patient_cannot_create_plans(self):
        self.client.logout()
        self.client.login(username="arjun", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("plan_create")).status_code, 403)
        self.assertEqual(self.client.post(reverse("plan_create"), plan_post(self.patient, [{"exercise": self.e1.pk}])).status_code, 403)


class PlanUpdateTests(TestCase):
    def setUp(self):
        self.therapist = make_therapist()
        self.patient = make_patient()
        self.e1 = make_exercise("Quad sets", created_by=self.therapist)
        self.e2 = make_exercise("Heel slides", created_by=self.therapist)
        self.plan, (self.item1,) = make_plan(self.patient, self.therapist, [self.e1])
        self.client.login(username="meera", password=PASSWORD)

    def row(self, item, **extra):
        return {"id": item.pk, "plan": self.plan.pk, "exercise": item.exercise_id, "sets": item.sets, "reps": item.reps, **extra}

    def test_add_an_exercise_to_an_existing_plan(self):
        data = plan_post(self.patient, [self.row(self.item1), {"exercise": self.e2.pk}])
        self.client.post(reverse("plan_update", args=[self.plan.pk]), data)
        self.assertEqual(self.plan.items.count(), 2)
        new_item = self.plan.items.get(exercise=self.e2)
        self.assertEqual(new_item.added_on, timezone.localdate())

    def test_remove_an_exercise(self):
        data = plan_post(self.patient, [self.row(self.item1, DELETE=True), {"exercise": self.e2.pk}])
        self.client.post(reverse("plan_update", args=[self.plan.pk]), data)
        self.assertEqual([i.exercise for i in self.plan.items.all()], [self.e2])

    def test_cannot_remove_every_exercise(self):
        data = plan_post(self.patient, [self.row(self.item1, DELETE=True)])
        response = self.client.post(reverse("plan_update", args=[self.plan.pk]), data)
        self.assertContains(response, "Add at least one exercise")
        self.assertEqual(self.plan.items.count(), 1)

    def test_patient_cannot_be_changed_on_edit(self):
        other = make_patient("kavya", "Kavya Reddy")
        data = plan_post(other, [self.row(self.item1)])
        self.client.post(reverse("plan_update", args=[self.plan.pk]), data)
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.patient, self.patient)

    def test_archived_exercise_stays_visible_in_existing_plan(self):
        self.e1.is_active = False
        self.e1.save()
        response = self.client.get(reverse("plan_update", args=[self.plan.pk]))
        self.assertContains(response, "Quad sets")

    def test_mark_completed_from_edit_form(self):
        data = plan_post(self.patient, [self.row(self.item1)], status="completed")
        data["start_date"] = self.plan.start_date.isoformat()
        self.client.post(reverse("plan_update", args=[self.plan.pk]), data)
        self.plan.refresh_from_db()
        self.assertEqual(self.plan.status, "completed")
        self.assertEqual(self.plan.state, "ended")

    def test_other_therapist_gets_404(self):
        make_therapist("ravi", "Dr. Ravi")
        self.client.logout()
        self.client.login(username="ravi", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("plan_update", args=[self.plan.pk])).status_code, 404)


class PlanVisibilityTests(TestCase):
    def setUp(self):
        self.therapist = make_therapist()
        self.other_therapist = make_therapist("ravi", "Dr. Ravi")
        self.arjun = make_patient()
        self.kavya = make_patient("kavya", "Kavya Reddy")
        self.e1 = make_exercise("Quad sets", created_by=self.therapist)
        self.plan, _ = make_plan(self.arjun, self.therapist, [self.e1], title="Arjun knee plan")
        make_plan(self.kavya, self.therapist, [self.e1], title="Kavya shoulder plan")

    def test_patient_list_shows_only_own_plans(self):
        self.client.login(username="arjun", password=PASSWORD)
        response = self.client.get(reverse("plan_list"))
        self.assertContains(response, "Arjun knee plan")
        self.assertNotContains(response, "Kavya shoulder plan")

    def test_therapist_list_shows_only_plans_they_made(self):
        self.client.login(username="ravi", password=PASSWORD)
        self.assertNotContains(self.client.get(reverse("plan_list")), "Arjun knee plan")
        self.client.logout()
        self.client.login(username="meera", password=PASSWORD)
        response = self.client.get(reverse("plan_list"))
        self.assertContains(response, "Arjun knee plan")
        self.assertContains(response, "Kavya shoulder plan")

    def test_plan_detail_visible_to_its_two_people_only(self):
        url = reverse("plan_detail", args=[self.plan.pk])
        for username, status in [("arjun", 200), ("meera", 200), ("kavya", 404), ("ravi", 404)]:
            self.client.logout()
            self.client.login(username=username, password=PASSWORD)
            self.assertEqual(self.client.get(url).status_code, status, username)

    def test_patient_detail_has_no_edit_button(self):
        self.client.login(username="arjun", password=PASSWORD)
        response = self.client.get(reverse("plan_detail", args=[self.plan.pk]))
        self.assertNotContains(response, reverse("plan_update", args=[self.plan.pk]))
        self.assertContains(response, "Step two")  # instructions are visible to the patient

    def test_anonymous_is_sent_to_login(self):
        self.assertEqual(self.client.get(reverse("plan_list")).status_code, 302)
