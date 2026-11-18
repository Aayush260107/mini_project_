from django.test import TestCase
from django.urls import reverse

from core.testing import PASSWORD, make_exercise, make_patient, make_therapist

from .models import Exercise


def exercise_data(**overrides):
    data = {
        "title": "Heel slides",
        "body_part": "knee",
        "difficulty": "easy",
        "description": "Gentle knee bend.",
        "instructions": "Lie down\nSlide heel toward you",
        "video_url": "",
    }
    data.update(overrides)
    return data


class ExerciseQuerySetTests(TestCase):
    def setUp(self):
        make_exercise("Wall squat", body_part="knee", difficulty="medium")
        make_exercise("Neck tilt", body_part="neck", description="Loosens the neck")
        make_exercise("Old move", body_part="knee", is_active=False)

    def test_active_hides_archived(self):
        self.assertEqual(Exercise.objects.active().count(), 2)

    def test_search_matches_title_and_description(self):
        self.assertEqual([e.title for e in Exercise.objects.search("squat")], ["Wall squat"])
        self.assertEqual([e.title for e in Exercise.objects.search("loosens")], ["Neck tilt"])

    def test_filters_can_be_chained(self):
        found = Exercise.objects.active().for_body_part("knee").for_difficulty("medium")
        self.assertEqual([e.title for e in found], ["Wall squat"])

    def test_empty_filters_change_nothing(self):
        self.assertEqual(Exercise.objects.search("").for_body_part("").for_difficulty("").count(), 3)


class ExerciseAccessTests(TestCase):
    def setUp(self):
        self.therapist = make_therapist()
        self.other = make_therapist("ravi", "Dr. Ravi")
        self.patient = make_patient()
        self.exercise = make_exercise(created_by=self.therapist)

    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(reverse("exercise_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_patient_cannot_open_library(self):
        self.client.login(username="arjun", password=PASSWORD)
        for name, args in [("exercise_list", []), ("exercise_create", []), ("exercise_detail", [self.exercise.pk])]:
            self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 403, name)

    def test_therapist_sees_library_and_detail(self):
        self.client.login(username="meera", password=PASSWORD)
        self.assertContains(self.client.get(reverse("exercise_list")), "Quad sets")
        self.assertContains(self.client.get(reverse("exercise_detail", args=[self.exercise.pk])), "Step two")


class ExerciseCrudTests(TestCase):
    def setUp(self):
        self.therapist = make_therapist()
        self.other = make_therapist("ravi", "Dr. Ravi")
        self.client.login(username="meera", password=PASSWORD)

    def test_create_sets_creator(self):
        response = self.client.post(reverse("exercise_create"), exercise_data())
        exercise = Exercise.objects.get(title="Heel slides")
        self.assertRedirects(response, reverse("exercise_detail", args=[exercise.pk]))
        self.assertEqual(exercise.created_by, self.therapist)

    def test_duplicate_title_is_rejected_ignoring_case(self):
        make_exercise("Heel slides", created_by=self.other)
        response = self.client.post(reverse("exercise_create"), exercise_data(title="heel SLIDES"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already exists")
        self.assertEqual(Exercise.objects.count(), 1)

    def test_unsafe_video_url_is_rejected(self):
        response = self.client.post(reverse("exercise_create"), exercise_data(video_url="javascript:alert(1)"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Exercise.objects.exists())

    def test_instructions_are_required(self):
        response = self.client.post(reverse("exercise_create"), exercise_data(instructions=""))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Exercise.objects.exists())

    def test_creator_can_edit(self):
        exercise = make_exercise(created_by=self.therapist)
        self.client.post(reverse("exercise_update", args=[exercise.pk]), exercise_data(title="Quad sets v2"))
        exercise.refresh_from_db()
        self.assertEqual(exercise.title, "Quad sets v2")

    def test_editing_keeps_own_title_valid(self):
        exercise = make_exercise("Heel slides", created_by=self.therapist)
        response = self.client.post(reverse("exercise_update", args=[exercise.pk]), exercise_data())
        self.assertRedirects(response, reverse("exercise_detail", args=[exercise.pk]))

    def test_other_therapist_cannot_edit_or_archive(self):
        exercise = make_exercise(created_by=self.other)
        self.assertEqual(self.client.get(reverse("exercise_update", args=[exercise.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("exercise_toggle_active", args=[exercise.pk])).status_code, 403)
        exercise.refresh_from_db()
        self.assertTrue(exercise.is_active)

    def test_archive_hides_from_list_until_requested(self):
        exercise = make_exercise("Heel slides", created_by=self.therapist)
        self.client.post(reverse("exercise_toggle_active", args=[exercise.pk]))
        exercise.refresh_from_db()
        self.assertFalse(exercise.is_active)
        self.assertNotContains(self.client.get(reverse("exercise_list")), "Heel slides")
        self.assertContains(self.client.get(reverse("exercise_list"), {"show_archived": "on"}), "Heel slides")

    def test_toggle_requires_post(self):
        exercise = make_exercise(created_by=self.therapist)
        self.assertEqual(self.client.get(reverse("exercise_toggle_active", args=[exercise.pk])).status_code, 405)


class ExerciseListFilterTests(TestCase):
    def setUp(self):
        self.therapist = make_therapist()
        self.client.login(username="meera", password=PASSWORD)
        make_exercise("Wall squat", body_part="knee")
        make_exercise("Neck tilt", body_part="neck")
        for i in range(10):
            make_exercise(f"Filler {i:02d}", body_part="hip")

    def test_search_and_body_part_filters(self):
        response = self.client.get(reverse("exercise_list"), {"q": "squat"})
        self.assertContains(response, "Wall squat")
        self.assertNotContains(response, "Neck tilt")
        response = self.client.get(reverse("exercise_list"), {"body_part": "neck"})
        self.assertContains(response, "Neck tilt")
        self.assertNotContains(response, "Wall squat")

    def test_pagination_keeps_filters_in_links(self):
        response = self.client.get(reverse("exercise_list"), {"body_part": "hip"})
        self.assertEqual(response.context["total"], 10)
        self.assertContains(response, "body_part=hip&page=2")
        page2 = self.client.get(reverse("exercise_list"), {"body_part": "hip", "page": 2})
        self.assertEqual(len(page2.context["page"]), 1)

    def test_empty_result_shows_message(self):
        self.assertContains(self.client.get(reverse("exercise_list"), {"q": "zzzz"}), "No exercises match")
