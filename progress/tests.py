from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.testing import PASSWORD, make_exercise, make_patient, make_plan, make_therapist
from plans.models import Plan

from .models import ProgressLog
from .queries import (
    adherence,
    average_pain,
    high_pain_logs,
    logs_for_plans,
    pain_by_day,
    therapist_patients,
    todays_items,
    week_summary,
)

TODAY = timezone.localdate


def log(item, days_ago, completed=True, pain=0, notes=""):
    return ProgressLog.objects.create(
        plan_exercise=item, log_date=TODAY() - timedelta(days=days_ago),
        completed=completed, pain_level=pain, notes=notes,
    )


class BaseCase(TestCase):
    def setUp(self):
        self.therapist = make_therapist()
        self.other_therapist = make_therapist("ravi", "Dr. Ravi")
        self.arjun = make_patient()
        self.kavya = make_patient("kavya", "Kavya Reddy")
        self.e1 = make_exercise("Quad sets", created_by=self.therapist)
        self.e2 = make_exercise("Heel slides", created_by=self.therapist)

    def login(self, username):
        self.client.logout()
        self.assertTrue(self.client.login(username=username, password=PASSWORD))


class TodaysItemsTests(BaseCase):
    def test_only_own_current_plans_are_included(self):
        mine, (item,) = make_plan(self.arjun, self.therapist, [self.e1], start_offset=-1)
        make_plan(self.arjun, self.therapist, [self.e2], start_offset=5)  # not started
        make_plan(self.arjun, self.therapist, [self.e2], start_offset=-1, status=Plan.Status.COMPLETED)
        make_plan(self.kavya, self.therapist, [self.e2], start_offset=-1)  # someone else
        self.assertEqual(todays_items(self.arjun), [item])

    def test_attaches_todays_log(self):
        _, (item,) = make_plan(self.arjun, self.therapist, [self.e1], start_offset=-1)
        log(item, 1)  # yesterday must not count
        self.assertIsNone(todays_items(self.arjun)[0].todays_log)
        today_log = log(item, 0)
        self.assertEqual(todays_items(self.arjun)[0].todays_log, today_log)


class AdherenceTests(BaseCase):
    def test_percent_of_exercise_days_completed(self):
        # started 4 days ago -> 5 days up to today, 2 exercises -> 10 exercise-days expected
        plan, (a, b) = make_plan(self.arjun, self.therapist, [self.e1, self.e2], start_offset=-4)
        for days_ago in (4, 3, 2):
            log(a, days_ago)
        log(b, 4)
        log(b, 3, completed=False, pain=6)  # logged but not completed: does not count as done
        result = adherence([plan], plan.start_date, TODAY())
        self.assertEqual(result, {"expected": 10, "done": 4, "percent": 40})

    def test_plan_that_has_not_started_has_no_percent(self):
        plan, _ = make_plan(self.arjun, self.therapist, [self.e1], start_offset=3)
        result = adherence([plan], plan.start_date, TODAY())
        self.assertEqual((result["expected"], result["percent"]), (0, None))

    def test_days_after_the_plan_ended_are_not_expected(self):
        plan, _ = make_plan(self.arjun, self.therapist, [self.e1], start_offset=-9, length=3)
        self.assertEqual(adherence([plan], TODAY() - timedelta(days=30), TODAY())["expected"], 3)

    def test_exercise_added_later_only_counts_from_the_day_it_was_added(self):
        plan, (a,) = make_plan(self.arjun, self.therapist, [self.e1], start_offset=-9)
        from plans.models import PlanExercise

        PlanExercise.objects.create(plan=plan, exercise=self.e2, added_on=TODAY() - timedelta(days=1))
        # 10 days for the first exercise + 2 days (yesterday and today) for the second
        self.assertEqual(adherence([plan], plan.start_date, TODAY())["expected"], 12)

    def test_window_limits_the_days_counted(self):
        plan, (a,) = make_plan(self.arjun, self.therapist, [self.e1], start_offset=-9)
        for days_ago in range(0, 10):
            log(a, days_ago)
        week = adherence([plan], TODAY() - timedelta(days=6), TODAY())
        self.assertEqual(week, {"expected": 7, "done": 7, "percent": 100})

    def test_logs_outside_the_plan_dates_are_ignored(self):
        plan, (a,) = make_plan(self.arjun, self.therapist, [self.e1], start_offset=-2, length=3)
        log(a, 6)  # before the plan started (for example the dates were edited later)
        self.assertEqual(adherence([plan], TODAY() - timedelta(days=10), TODAY())["done"], 0)


class PainQueryTests(BaseCase):
    def test_average_and_daily_series(self):  # average for the headline number, highest for the chart
        plan, (a, b) = make_plan(self.arjun, self.therapist, [self.e1, self.e2], start_offset=-3)
        log(a, 2, pain=2)
        log(b, 2, pain=4)
        log(a, 1, pain=8)
        logs = logs_for_plans([plan])
        self.assertEqual(average_pain(logs), 4.7)
        series = pain_by_day(logs, TODAY() - timedelta(days=13))
        self.assertEqual([(d["level"], d["height"]) for d in series], [(4, 40), (8, 80)])  # highest of each day

    def test_empty_values(self):
        plan, _ = make_plan(self.arjun, self.therapist, [self.e1])
        self.assertIsNone(average_pain(logs_for_plans([plan])))
        self.assertEqual(pain_by_day(logs_for_plans([plan]), TODAY()), [])

    def test_zero_pain_still_draws_a_visible_bar(self):
        plan, (a,) = make_plan(self.arjun, self.therapist, [self.e1], start_offset=-1)
        log(a, 0, pain=0)
        self.assertEqual(pain_by_day(logs_for_plans([plan]), TODAY())[0]["height"], 5)

    def test_week_summary(self):
        plan, (a,) = make_plan(self.arjun, self.therapist, [self.e1], start_offset=-2)
        log(a, 0, pain=2)
        log(a, 1, pain=4)
        summary = week_summary([plan])
        self.assertEqual((summary["done"], summary["expected"], summary["percent"]), (2, 3, 67))
        self.assertEqual(summary["avg_pain"], 3.0)
        self.assertEqual(summary["last_log_date"], TODAY())


class TherapistQueryTests(BaseCase):
    def test_patients_are_derived_from_plans(self):
        make_plan(self.arjun, self.therapist, [self.e1])
        make_plan(self.arjun, self.therapist, [self.e2], title="Second")
        make_plan(self.kavya, self.other_therapist, [self.e1])
        self.assertEqual(list(therapist_patients(self.therapist)), [self.arjun])  # once, not twice
        self.assertEqual(list(therapist_patients(self.other_therapist)), [self.kavya])

    def test_high_pain_logs_only_recent_and_own(self):
        _, (a,) = make_plan(self.arjun, self.therapist, [self.e1], start_offset=-10)
        _, (k,) = make_plan(self.kavya, self.other_therapist, [self.e1], start_offset=-10)
        recent = log(a, 1, pain=8)
        log(a, 2, pain=6)    # below the threshold
        log(a, 9, pain=9)    # too old
        log(k, 1, pain=10)   # another therapist's patient
        self.assertEqual(list(high_pain_logs(self.therapist)), [recent])


class LogExerciseViewTests(BaseCase):
    def setUp(self):
        super().setUp()
        self.plan, (self.item,) = make_plan(self.arjun, self.therapist, [self.e1], start_offset=-1)
        self.url = reverse("log_exercise", args=[self.item.pk])
        self.login("arjun")

    def post(self, **fields):
        data = {f"{self.item.pk}-pain_level": 2, f"{self.item.pk}-notes": "", f"{self.item.pk}-completed": "on"}
        data.update({f"{self.item.pk}-{k}": v for k, v in fields.items()})
        return self.client.post(self.url, data)

    def test_saves_a_log_for_today(self):
        response = self.post(pain_level=5, notes="Stiff at the end")
        self.assertRedirects(response, reverse("today_plan"))
        saved = ProgressLog.objects.get()
        self.assertEqual((saved.log_date, saved.completed, saved.pain_level, saved.notes), (TODAY(), True, 5, "Stiff at the end"))

    def test_saving_twice_updates_instead_of_duplicating(self):
        self.post(pain_level=2)
        self.post(pain_level=7, notes="Worse")
        self.assertEqual(ProgressLog.objects.count(), 1)
        self.assertEqual(ProgressLog.objects.get().pain_level, 7)

    def test_can_record_a_skipped_exercise_with_pain(self):
        self.client.post(self.url, {f"{self.item.pk}-pain_level": 9, f"{self.item.pk}-notes": "Too painful"})
        saved = ProgressLog.objects.get()
        self.assertFalse(saved.completed)
        self.assertEqual(saved.pain_level, 9)

    def test_pain_out_of_range_is_rejected(self):
        self.post(pain_level=11)
        self.assertFalse(ProgressLog.objects.exists())

    def test_cannot_log_for_another_patients_exercise(self):
        self.login("kavya")
        self.assertEqual(self.post().status_code, 404)
        self.assertFalse(ProgressLog.objects.exists())

    def test_cannot_log_for_a_plan_that_is_not_running(self):
        self.plan.status = Plan.Status.COMPLETED
        self.plan.save()
        self.assertEqual(self.post().status_code, 404)

    def test_get_is_not_allowed(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_therapist_cannot_log(self):
        self.login("meera")
        self.assertEqual(self.post().status_code, 403)


class PatientPagesTests(BaseCase):
    def setUp(self):
        super().setUp()
        self.plan, (self.a, self.b) = make_plan(self.arjun, self.therapist, [self.e1, self.e2], start_offset=-3)
        self.login("arjun")

    def test_today_page_lists_exercises_and_progress(self):
        log(self.a, 0, pain=2)
        response = self.client.get(reverse("today_plan"))
        self.assertContains(response, "Quad sets")
        self.assertContains(response, "Heel slides")
        self.assertContains(response, "1 of 2 exercises done")
        self.assertContains(response, "Update")  # the saved one offers Update, the other offers Save

    def test_today_page_when_nothing_is_scheduled(self):
        self.login("kavya")
        self.assertContains(self.client.get(reverse("today_plan")), "Nothing scheduled for today")

    def test_today_page_mentions_upcoming_plan(self):
        make_plan(self.kavya, self.therapist, [self.e1], start_offset=4, title="Shoulder start")
        self.login("kavya")
        self.assertContains(self.client.get(reverse("today_plan")), "Shoulder start")

    def test_my_progress_shows_numbers_chart_and_entries(self):
        log(self.a, 1, pain=3, notes="Felt fine")
        response = self.client.get(reverse("my_progress"))
        self.assertContains(response, "Felt fine")
        self.assertContains(response, "highest pain 3 / 10")
        self.assertContains(response, self.plan.title)

    def test_my_progress_does_not_leak_other_patients(self):
        _, (k,) = make_plan(self.kavya, self.therapist, [self.e1], start_offset=-1, title="Kavya private plan")
        log(k, 0, notes="kavya secret note")
        response = self.client.get(reverse("my_progress"))
        self.assertNotContains(response, "kavya secret note")
        self.assertNotContains(response, "Kavya private plan")

    def test_patient_cannot_open_therapist_pages(self):
        self.assertEqual(self.client.get(reverse("patient_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("patient_progress", args=[self.arjun.pk])).status_code, 403)

    def test_therapist_cannot_open_patient_pages(self):
        self.login("meera")
        self.assertEqual(self.client.get(reverse("today_plan")).status_code, 403)
        self.assertEqual(self.client.get(reverse("my_progress")).status_code, 403)


class TherapistPagesTests(BaseCase):
    def setUp(self):
        super().setUp()
        _, (self.a,) = make_plan(self.arjun, self.therapist, [self.e1], start_offset=-3)
        log(self.a, 1, pain=9, notes="Sharp pain on landing")
        self.login("meera")

    def test_patient_list_has_my_patients_only(self):
        make_plan(self.kavya, self.other_therapist, [self.e1])
        response = self.client.get(reverse("patient_list"))
        self.assertContains(response, "Arjun Kumar")
        self.assertNotContains(response, "Kavya Reddy")

    def test_patient_progress_shows_logs_with_notes(self):
        response = self.client.get(reverse("patient_progress", args=[self.arjun.pk]))
        self.assertContains(response, "Sharp pain on landing")
        self.assertContains(response, "9/10")

    def test_patient_progress_hides_other_therapists_plans(self):
        _, (other_item,) = make_plan(self.arjun, self.other_therapist, [self.e2], start_offset=-1, title="Ravi plan")
        log(other_item, 0, notes="ravi only note")
        response = self.client.get(reverse("patient_progress", args=[self.arjun.pk]))
        self.assertNotContains(response, "ravi only note")
        self.assertNotContains(response, "Ravi plan")

    def test_other_therapist_gets_404_for_this_patient(self):
        self.login("ravi")
        self.assertEqual(self.client.get(reverse("patient_progress", args=[self.arjun.pk])).status_code, 404)

    def test_patient_without_plan_from_me_gets_404(self):
        self.assertEqual(self.client.get(reverse("patient_progress", args=[self.kavya.pk])).status_code, 404)


class DashboardTests(BaseCase):
    def test_patient_dashboard_with_no_data(self):
        self.login("arjun")
        response = self.client.get(reverse("patient_dashboard"))
        self.assertContains(response, "No exercises scheduled")
        self.assertContains(response, "No active plans")

    def test_patient_dashboard_with_data(self):
        plan, (a, b) = make_plan(self.arjun, self.therapist, [self.e1, self.e2], start_offset=-1, title="Knee phase 1")
        log(a, 0, pain=3)
        self.login("arjun")
        response = self.client.get(reverse("patient_dashboard"))
        self.assertContains(response, "of 2 done")
        self.assertContains(response, "Knee phase 1")
        self.assertContains(response, "Quad sets")
        self.assertEqual(response.context["today_done"], 1)
        self.assertEqual(response.context["today_percent"], 50)

    def test_therapist_dashboard_counts_and_attention_list(self):
        _, (a,) = make_plan(self.arjun, self.therapist, [self.e1], start_offset=-2)
        make_plan(self.kavya, self.other_therapist, [self.e2], start_offset=-2)
        log(a, 0, pain=8, notes="Burning feeling")
        self.login("meera")
        response = self.client.get(reverse("therapist_dashboard"))
        self.assertEqual(response.context["patient_count"], 1)
        self.assertEqual(response.context["active_plan_count"], 1)
        self.assertEqual(response.context["exercise_count"], 2)
        self.assertContains(response, "Burning feeling")
        self.assertContains(response, "Arjun Kumar")
        self.assertNotContains(response, "Kavya Reddy")

    def test_therapist_dashboard_empty(self):
        self.login("meera")
        response = self.client.get(reverse("therapist_dashboard"))
        self.assertContains(response, "No high pain reports")


class NavbarTests(BaseCase):
    def test_role_links(self):
        self.login("meera")
        html = self.client.get(reverse("home")).content.decode()
        self.assertIn(reverse("exercise_list"), html)
        self.assertNotIn(reverse("today_plan"), html)
        self.login("arjun")
        html = self.client.get(reverse("home")).content.decode()
        self.assertIn(reverse("today_plan"), html)
        self.assertNotIn(reverse("exercise_list"), html)
