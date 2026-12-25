import re

from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import User


_DIGITS = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')


def normalize_digits(value):
    """ارقام فارسی/عربی را به لاتین تبدیل می‌کند و فاصله‌های اطراف را حذف می‌کند."""
    return (value or '').translate(_DIGITS).strip()


def is_valid_national_code(code):
    """اعتبارسنجی کد ملی ایران (۱۰ رقم + رقم کنترل)."""
    if not re.fullmatch(r'\d{10}', code) or len(set(code)) == 1:
        return False
    total = sum(int(code[i]) * (10 - i) for i in range(9))
    r = total % 11
    check = int(code[9])
    return check == r if r < 2 else check == 11 - r


class LoginForm(AuthenticationForm):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields['username'].label = 'کد ملی'
        self.fields['username'].widget.attrs.update({'inputmode': 'numeric', 'dir': 'ltr'})

    def clean_username(self):
        return normalize_digits(self.cleaned_data['username'])

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if user.is_professor and not user.is_approved:
            raise forms.ValidationError('حساب استاد شما هنوز توسط مدیر تأیید نشده است.', code='not_approved')


class _BaseSignUp(forms.ModelForm):
    """ثبت‌نام فقط با نام، نام خانوادگی و کد ملی؛ کد ملی هم نام کاربری است و هم رمز عبور."""
    role = None
    national_code = forms.CharField(
        label='کد ملی', max_length=20,
        widget=forms.TextInput(attrs={'inputmode': 'numeric', 'dir': 'ltr', 'autocomplete': 'off'}),
        help_text='رمز عبور شما همین کد ملی خواهد بود.')

    class Meta:
        model = User
        fields = ('first_name', 'last_name')
        labels = {'first_name': 'نام', 'last_name': 'نام خانوادگی'}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields['first_name'].required = True
        self.fields['last_name'].required = True

    def clean_national_code(self):
        code = normalize_digits(self.cleaned_data['national_code'])
        if not is_valid_national_code(code):
            raise forms.ValidationError('کد ملی معتبر نیست. باید ۱۰ رقم و صحیح باشد.')
        if User.objects.filter(username__iexact=code).exists():
            raise forms.ValidationError('با این کد ملی قبلاً ثبت‌نام شده است.')
        return code

    def save(self, commit=True):
        user = super().save(commit=False)
        code = self.cleaned_data['national_code']
        user.username = code
        user.set_password(code)
        user.role = self.role
        user.is_approved = self.role == User.STUDENT
        if commit:
            user.save()
        return user


class StudentSignUpForm(_BaseSignUp):
    role = User.STUDENT


class ProfessorSignUpForm(_BaseSignUp):
    role = User.PROFESSOR


class SettingsForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('notifications_enabled',)