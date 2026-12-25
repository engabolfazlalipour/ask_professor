from django.contrib import messages as flash
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render

from . import throttle
from .forms import LoginForm, normalize_digits, ProfessorSignUpForm, SettingsForm, StudentSignUpForm

def signup(request):
    return render(request, 'accounts/signup.html')


def signup_student(request):
    form = StudentSignUpForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        login(request, form.save())
        return redirect('inbox')
    return render(request, 'accounts/signup_form.html', {'form': form, 'who': 'دانشجو', 'tilt': 'tilt-a'})


def signup_professor(request):
    form = ProfessorSignUpForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('signup_pending')
    return render(request, 'accounts/signup_form.html', {'form': form, 'who': 'استاد', 'tilt': 'tilt-b'})


def signup_pending(request):
    return render(request, 'accounts/pending.html')


@login_required
def settings_view(request):
    user = request.user
    if user.is_professor and not user.is_approved:
        raise PermissionDenied
    form = SettingsForm(request.POST if request.method == 'POST' else None, instance=user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        flash.success(request, 'تنظیمات ذخیره شد.')
        return redirect('settings')
    return render(request, 'accounts/settings.html', {'form': form})


class ThrottledLoginView(auth_views.LoginView):
    """ورود با محدودیت تعداد تلاش ناموفق (بر اساس IP و نام کاربری)."""
    template_name = 'accounts/login.html'
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        if throttle.is_blocked(request, normalize_digits(request.POST.get('username', ''))):
            ctx = self.get_context_data(form=self.get_form_class()(request), throttled=True)
            resp = self.render_to_response(ctx)
            resp.status_code = 429
            return resp
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        throttle.register_failure(self.request, normalize_digits(self.request.POST.get('username', '')))
        return super().form_invalid(form)

    def form_valid(self, form):
        throttle.reset(self.request, normalize_digits(self.request.POST.get('username', '')))
        return super().form_valid(form)