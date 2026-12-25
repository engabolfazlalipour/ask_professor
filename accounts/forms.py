from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import User


class LoginForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if user.is_professor and not user.is_approved:
            raise forms.ValidationError('حساب استاد شما هنوز توسط مدیر تأیید نشده است.', code='not_approved')


class _BaseSignUp(UserCreationForm):
    role = None

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = self.role
        user.is_approved = self.role == User.STUDENT
        if commit:
            user.save()
        return user


class StudentSignUpForm(_BaseSignUp):
    role = User.STUDENT

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'username', 'student_id')
        labels = {'first_name': 'نام', 'last_name': 'نام خانوادگی', 'username': 'نام کاربری',
                  'student_id': 'شماره دانشجویی (اختیاری)'}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields['first_name'].required = True
        self.fields['last_name'].required = True
        self.fields['student_id'].required = False


class ProfessorSignUpForm(_BaseSignUp):
    role = User.PROFESSOR

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'username')
        labels = {'first_name': 'نام', 'last_name': 'نام خانوادگی', 'username': 'نام کاربری'}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields['first_name'].required = True
        self.fields['last_name'].required = True


class SettingsForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('notifications_enabled',)
