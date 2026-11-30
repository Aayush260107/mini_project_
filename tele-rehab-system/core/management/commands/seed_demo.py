"""Fill the database with demo data for the project exhibition.

Usage: python manage.py seed_demo
Creates 1 therapist, 2 patients, a starter exercise library, two plans and
about 10 days of progress logs. Safe to run more than once.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import PatientProfile, TherapistProfile, User
from appointments.models import Appointment
from exercises.models import Exercise
from plans.models import Plan, PlanExercise
from tracking.models import ProgressLog

PASSWORD = "Rehab@12345"

E = Exercise.BodyArea
D = Exercise.Difficulty
EXERCISES = [
    ("Neck side stretch", E.NECK, D.EASY, "Gently tilt the head to each side.", "Sit tall. Tilt your ear toward your shoulder. Hold 15 seconds each side."),
    ("Chin tucks", E.NECK, D.EASY, "Draw the chin straight back to align the neck.", "Look straight ahead, glide the chin back, hold 5 seconds, release."),
    ("Shoulder raises", E.SHOULDER, D.EASY, "Lift the arms to shoulder height and lower slowly.", "Stand with arms by your sides. Raise to shoulder height, pause, lower for 3 seconds."),
    ("Wall push-ups", E.SHOULDER, D.MODERATE, "A gentle push-up against a wall.", "Hands on the wall at chest height. Bend the elbows, then push back."),
    ("Pendulum swings", E.SHOULDER, D.EASY, "Let the arm hang and swing in small circles.", "Lean forward, support yourself with the other hand, swing the arm gently."),
    ("Cat-cow stretch", E.BACK, D.EASY, "Alternately arch and round the back on all fours.", "On hands and knees, arch up, then drop the belly. Move slowly with your breath."),
    ("Bridge", E.BACK, D.MODERATE, "Lift the hips from lying down to strengthen back and glutes.", "Lie on your back, knees bent. Lift the hips, hold 5 seconds, lower."),
    ("Wrist flexor stretch", E.ARM, D.EASY, "Stretch the forearm by gently bending the wrist back.", "Arm out, palm up. Use the other hand to pull the fingers down. Hold 15 seconds."),
    ("Heel slides", E.KNEE, D.EASY, "Slide the heel toward the buttock to bend the knee.", "Lie on your back. Slide one heel toward you, then straighten."),
    ("Straight leg raise", E.KNEE, D.MODERATE, "Strengthen the thigh without bending the knee.", "Lie on your back, one knee bent. Lift the straight leg to knee height, lower slowly."),
    ("Ankle alphabet", E.ANKLE, D.EASY, "Trace the alphabet in the air with your foot.", "Sit with the leg lifted. Draw each letter slowly with your toes."),
    ("Mini squats", E.HIP, D.HARD, "Shallow squats to build leg and hip strength.", "Feet shoulder-width apart. Bend knees to about 45 degrees, keep the back straight, rise."),
]


class Command(BaseCommand):
    help = "Create demo users, exercises, plans and progress logs."

    def handle(self, *args, **options):
        today = timezone.localdate()

        def make_user(username, role, full_name, profile_model, **extra):
            user, created = User.objects.get_or_create(username=username, defaults={"role": role, "email": f"{username}@example.com"})
            if created:
                user.set_password(PASSWORD)
                user.save()
            profile_model.objects.get_or_create(user=user, defaults={"full_name": full_name, **extra})
            return user

        t_user = make_user("dr_meera", User.Role.THERAPIST, "Dr. Meera Nair", TherapistProfile, specialization="Orthopaedic physiotherapy")
        p1 = make_user("ravi", User.Role.PATIENT, "Ravi Kumar", PatientProfile, age=34).patient_profile
        p2 = make_user("anita", User.Role.PATIENT, "Anita Sharma", PatientProfile, age=52).patient_profile
        therapist = t_user.therapist_profile

        library = {}
        for name, area, level, desc, how in EXERCISES:
            library[name], _ = Exercise.objects.get_or_create(
                name=name, defaults={"body_area": area, "difficulty": level, "description": desc, "instructions": how, "created_by": t_user}
            )

        def make_plan(patient, title, items, start_back):
            plan, created = Plan.objects.get_or_create(
                therapist=therapist, patient=patient, title=title,
                defaults={"start_date": today - timedelta(days=start_back), "end_date": today + timedelta(days=20)},
            )
            if created:
                for name, sets, reps, days in items:
                    PlanExercise.objects.create(plan=plan, exercise=library[name], sets=sets, reps=reps, days_per_week=days)
            return plan, created

        plan1, c1 = make_plan(p1, "Shoulder recovery", [("Pendulum swings", 2, 15, 7), ("Shoulder raises", 3, 10, 5), ("Wall push-ups", 2, 12, 3)], 9)
        plan2, c2 = make_plan(p2, "Knee strengthening", [("Heel slides", 3, 10, 7), ("Straight leg raise", 3, 12, 5), ("Bridge", 2, 10, 3)], 9)

        # Logs: Ravi follows the plan closely, Anita misses more days. Only on first run.
        for plan, created, skip_every in ((plan1, c1, 7), (plan2, c2, 2)):
            if not created:
                continue
            for item in plan.items.all():
                step = max(1, 7 // item.days_per_week)
                for back in range(9, 0, -step):
                    if back % skip_every == 0 and skip_every == 2:
                        continue
                    ProgressLog.objects.get_or_create(
                        plan_exercise=item, date=today - timedelta(days=back),
                        defaults={"completed": True, "pain_level": max(0, 5 - (9 - back) // 2)},
                    )

        if not Appointment.objects.exists():
            when = timezone.now().replace(minute=0, second=0, microsecond=0)
            Appointment.objects.create(patient=p1, therapist=therapist, scheduled_at=when + timedelta(days=2), reason="Review shoulder progress",
                                       status=Appointment.Status.CONFIRMED, meeting_link="https://meet.example.com/rehab-demo")
            Appointment.objects.create(patient=p2, therapist=therapist, scheduled_at=when + timedelta(days=3), reason="Knee pain check-in")

        self.stdout.write(self.style.SUCCESS(f"Demo data ready. Log in as dr_meera, ravi or anita (password: {PASSWORD})."))
