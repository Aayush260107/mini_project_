from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User

from .forms import ExerciseForm
from .models import Exercise


@login_required
def exercise_list(request):
    """Library page with search and filters (body area, difficulty)."""
    exercises = Exercise.objects.all()
    q = request.GET.get("q", "").strip()
    area = request.GET.get("area", "")
    level = request.GET.get("level", "")
    if q:
        exercises = exercises.filter(Q(name__icontains=q) | Q(description__icontains=q))
    if area in Exercise.BodyArea.values:
        exercises = exercises.filter(body_area=area)
    if level in Exercise.Difficulty.values:
        exercises = exercises.filter(difficulty=level)
    context = {
        "exercises": exercises,
        "q": q,
        "area": area,
        "level": level,
        "areas": Exercise.BodyArea.choices,
        "levels": Exercise.Difficulty.choices,
    }
    return render(request, "exercises/list.html", context)


@login_required
def exercise_detail(request, pk):
    return render(request, "exercises/detail.html", {"exercise": get_object_or_404(Exercise, pk=pk)})


@role_required(User.Role.THERAPIST)
def exercise_create(request):
    form = ExerciseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        exercise = form.save(commit=False)
        exercise.created_by = request.user
        exercise.save()
        messages.success(request, f"'{exercise.name}' added to the library.")
        return redirect("exercise_detail", pk=exercise.pk)
    return render(request, "exercises/form.html", {"form": form, "title": "Add an exercise"})


@role_required(User.Role.THERAPIST)
def exercise_edit(request, pk):
    exercise = get_object_or_404(Exercise, pk=pk)
    form = ExerciseForm(request.POST or None, instance=exercise)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Exercise updated.")
        return redirect("exercise_detail", pk=exercise.pk)
    return render(request, "exercises/form.html", {"form": form, "title": f"Edit {exercise.name}"})


@role_required(User.Role.THERAPIST)
@require_POST
def exercise_delete(request, pk):
    exercise = get_object_or_404(Exercise, pk=pk)
    if exercise.plan_items.exists():
        messages.error(request, "This exercise is used in a plan, so it can't be deleted.")
        return redirect("exercise_detail", pk=pk)
    exercise.delete()
    messages.success(request, "Exercise deleted.")
    return redirect("exercise_list")
