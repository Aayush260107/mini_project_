"""Fill the database with demo data for the project review.

    python manage.py seed_demo

Creates a library of exercises, one therapist, two patients, two plans and about a week of
progress logs, so every dashboard has something to show. Safe to run more than once.
Only runs when DEBUG is True, so it can never put demo accounts on a real server.
"""
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import PatientProfile, TherapistProfile, User
from exercises.models import Exercise
from plans.models import Plan, PlanExercise
from progress.models import ProgressLog

DEMO_PASSWORD = "Demo@12345"

B, D = Exercise.BodyPart, Exercise.Difficulty

EXERCISES = [
    ("Quad sets", B.KNEE, D.EASY, "Tightens the thigh muscle without moving the knee.",
     "Sit or lie with your leg straight\nPress the back of your knee down into the bed\nHold for 5 seconds, then relax"),
    ("Straight leg raise", B.KNEE, D.EASY, "Strengthens the front of the thigh after knee surgery.",
     "Lie on your back, one knee bent\nTighten the thigh of the straight leg\nLift it to the height of the bent knee\nLower slowly"),
    ("Heel slides", B.KNEE, D.EASY, "Gently restores knee bending.",
     "Lie on your back\nSlide your heel toward your buttock\nHold for 3 seconds\nSlide back"),
    ("Wall squat", B.KNEE, D.MEDIUM, "Builds leg strength with back support.",
     "Stand with your back against a wall\nSlide down until knees are slightly bent\nHold for 5 seconds\nSlide back up"),
    ("Calf raises", B.ANKLE, D.EASY, "Strengthens the calf and ankle.",
     "Stand holding a chair\nRise onto your toes\nLower slowly"),
    ("Ankle circles", B.ANKLE, D.EASY, "Keeps the ankle joint mobile.",
     "Sit with your foot off the floor\nDraw slow circles with your toes\nChange direction after 10 circles"),
    ("Pendulum swings", B.SHOULDER, D.EASY, "Relaxes the shoulder and eases stiffness.",
     "Lean forward holding a table with your good arm\nLet the other arm hang loose\nSwing it gently in small circles"),
    ("Wall slides", B.SHOULDER, D.MEDIUM, "Improves how high the arm can reach.",
     "Stand facing a wall, hands on the wall\nSlide your hands up as far as comfortable\nSlowly slide back down"),
    ("Shoulder blade squeeze", B.SHOULDER, D.EASY, "Strengthens the muscles between the shoulder blades.",
     "Sit tall with arms by your sides\nSqueeze your shoulder blades together\nHold for 5 seconds, then relax"),
    ("Chin tucks", B.NECK, D.EASY, "Relieves neck strain from desk work.",
     "Sit tall\nPull your chin straight back (make a double chin)\nHold for 5 seconds"),
    ("Neck side stretch", B.NECK, D.EASY, "Loosens tight neck muscles.",
     "Sit tall\nTilt your ear toward your shoulder\nHold for 20 seconds\nSwitch sides"),
    ("Cat-cow stretch", B.BACK, D.EASY, "Mobilises the spine.",
     "Start on hands and knees\nArch your back up and tuck your chin\nThen let your belly sink and look up"),
    ("Bridge", B.BACK, D.MEDIUM, "Strengthens the lower back, hips and glutes.",
     "Lie on your back with knees bent\nLift your hips until your body is a straight line\nHold for 5 seconds, then lower"),
    ("Hip flexor stretch", B.HIP, D.MEDIUM, "Stretches the front of the hip.",
     "Kneel on one knee with the other foot forward\nTuck your hips and lean slightly forward\nHold for 20 seconds"),
    ("Clamshells", B.HIP, D.EASY, "Strengthens the outer hip.",
     "Lie on your side with knees bent\nKeep your feet together and open the top knee\nLower slowly"),
    ("Wrist flexor stretch", B.ARM, D.EASY, "Eases wrist and forearm tightness.",
     "Extend your arm, palm up\nGently pull your fingers back with the other hand\nHold for 15 seconds"),
]


class Command(BaseCommand):
    help = "Create demo exercises, users, plans and progress logs (development only)."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs when DEBUG is True.")
        today = timezone.localdate()

        therapist = self.user("demo_therapist", User.Role.THERAPIST, "Dr. Meera Nair")
        arjun = self.user("demo_arjun", User.Role.PATIENT, "Arjun Kumar")
        kavya = self.user("demo_kavya", User.Role.PATIENT, "Kavya Reddy")

        library = {}
        for title, body_part, difficulty, description, instructions in EXERCISES:
            library[title], _ = Exercise.objects.get_or_create(
                title=title,
                defaults={
                    "body_part": body_part, "difficulty": difficulty, "description": description,
                    "instructions": instructions, "created_by": therapist,
                },
            )

        knee_start = today - timedelta(days=9)
        knee = self.plan(
            arjun, therapist, "Knee recovery, phase 1", "Go slowly and stop if the pain gets sharp.",
            knee_start, today + timedelta(days=4),
            ["Quad sets", "Straight leg raise", "Heel slides", "Wall squat"], library,
        )
        shoulder_start = today - timedelta(days=5)
        shoulder = self.plan(
            kavya, therapist, "Shoulder mobility", "Aim for smooth, pain-free movement.",
            shoulder_start, today + timedelta(days=9),
            ["Pendulum swings", "Wall slides", "Shoulder blade squeeze"], library,
        )

        # Arjun: about a week of logs, pain slowly dropping; two of four done today.
        for j, item in enumerate(knee.items.all()):
            for days_ago in range(9, 0, -1):
                self.log(item, today - timedelta(days=days_ago), completed=(days_ago + j) % 5 != 0,
                         pain=max(1, 5 - (9 - days_ago) // 3 + j % 2))
            if j < 2:
                self.log(item, today, completed=True, pain=2, notes="Felt easier today" if j == 0 else "")

        # Kavya: one bad day so the therapist dashboard has an item under "Needs attention".
        pains = {5: 3, 4: 3, 3: 4, 2: 8, 1: 5}
        for j, item in enumerate(shoulder.items.all()):
            for days_ago, pain in pains.items():
                bad = days_ago == 2 and j == 1  # only one exercise hurt on the bad day
                self.log(item, today - timedelta(days=days_ago), completed=not bad,
                         pain=pain if (bad or days_ago != 2) else 4,
                         notes="Sharp pain when lifting the arm" if bad else "")

        self.stdout.write(self.style.SUCCESS("Demo data ready. Log in with password " + DEMO_PASSWORD))
        self.stdout.write("  therapist: demo_therapist\n  patients:  demo_arjun, demo_kavya")

    def user(self, username, role, full_name):
        user, created = User.objects.get_or_create(
            username=username, defaults={"role": role, "email": f"{username}@example.com"}
        )
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save()
        profile_model = TherapistProfile if role == User.Role.THERAPIST else PatientProfile
        profile_model.objects.get_or_create(user=user, defaults={"full_name": full_name})
        return user

    def plan(self, patient, therapist, title, notes, start, end, exercise_titles, library):
        plan, created = Plan.objects.get_or_create(
            patient=patient, therapist=therapist, title=title,
            defaults={"notes": notes, "start_date": start, "end_date": end},
        )
        for exercise_title in exercise_titles:
            PlanExercise.objects.get_or_create(
                plan=plan, exercise=library[exercise_title], defaults={"added_on": start, "sets": 3, "reps": 10}
            )
        return plan

    def log(self, item, day, completed, pain, notes=""):
        ProgressLog.objects.update_or_create(
            plan_exercise=item, log_date=day, defaults={"completed": completed, "pain_level": pain, "notes": notes}
        )
