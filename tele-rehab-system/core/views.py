from django.views.generic import TemplateView


class HomeView(TemplateView):
    """The public landing page."""
    template_name = "home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["steps"] = [
            {"title": "Sign up", "text": "Create an account as a patient or therapist."},
            {"title": "Get your plan", "text": "Your therapist assigns exercises just for you."},
            {"title": "Exercise and log", "text": "Tick off exercises and record how you feel."},
            {"title": "Review together", "text": "Your therapist tracks progress and adjusts the plan."},
        ]
        return context
