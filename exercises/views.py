from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User

from .forms import ExerciseFilterForm, ExerciseForm
from .models import Exercise

# The library is for therapists only. Patients see exercise details inside their plans.
therapist_only = role_required(User.Role.THERAPIST)


@therapist_only
def exercise_list(request):
    filters = ExerciseFilterForm(request.GET or None)
    exercises = Exercise.objects.all()
    if filters.is_valid():
        data = filters.cleaned_data
        exercises = (
            exercises.search(data["q"]).for_body_part(data["body_part"]).for_difficulty(data["difficulty"])
        )
        if not data["show_archived"]:
            exercises = exercises.active()
    else:
        exercises = exercises.active()

    paginator = Paginator(exercises, 9)
    page = paginator.get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)  # the pagination links add their own page number
    context = {"filters": filters, "page": page, "total": paginator.count, "querystring": params.urlencode()}
    return render(request, "exercises/exercise_list.html", context)


@therapist_only
def exercise_detail(request, pk):
    exercise = get_object_or_404(Exercise.objects.select_related("created_by"), pk=pk)
    context = {
        "exercise": exercise,
        "can_edit": exercise.can_be_edited_by(request.user),
        "plans_using": exercise.plan_items.count(),
    }
    return render(request, "exercises/exercise_detail.html", context)


@therapist_only
def exercise_create(request):
    form = ExerciseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        exercise = form.save(commit=False)
        exercise.created_by = request.user
        exercise.save()
        messages.success(request, f'"{exercise.title}" was added to the library.')
        return redirect("exercise_detail", pk=exercise.pk)
    return render(request, "exercises/exercise_form.html", {"form": form, "exercise": None})


@therapist_only
def exercise_update(request, pk):
    exercise = get_object_or_404(Exercise, pk=pk)
    if not exercise.can_be_edited_by(request.user):
        raise PermissionDenied
    form = ExerciseForm(request.POST or None, instance=exercise)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Exercise updated.")
        return redirect("exercise_detail", pk=exercise.pk)
    return render(request, "exercises/exercise_form.html", {"form": form, "exercise": exercise})


@therapist_only
@require_POST
def exercise_toggle_active(request, pk):
    """Archive an exercise (hide it from new plans) or bring it back."""
    exercise = get_object_or_404(Exercise, pk=pk)
    if not exercise.can_be_edited_by(request.user):
        raise PermissionDenied
    exercise.is_active = not exercise.is_active
    exercise.save(update_fields=["is_active", "updated_at"])
    messages.success(request, "Exercise restored." if exercise.is_active else "Exercise archived.")
    return redirect("exercise_detail", pk=exercise.pk)
