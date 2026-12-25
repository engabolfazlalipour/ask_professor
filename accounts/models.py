from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models


class User(AbstractUser):
    STUDENT, PROFESSOR = 'student', 'professor'
    ROLES = [(STUDENT, 'دانشجو'), (PROFESSOR, 'استاد')]

    role = models.CharField('نقش', max_length=10, choices=ROLES, default=STUDENT)
    student_id = models.CharField(
        'شماره دانشجویی', max_length=20, blank=True, default='',
        validators=[RegexValidator(r'^\d*$', 'شماره دانشجویی فقط شامل رقم باشد.')])
    is_approved = models.BooleanField('تأیید شده', default=True,
                                      help_text='استادهایی که از صفحه ثبت‌نام می‌آیند تا تأیید مدیر نمی‌توانند وارد شوند.')
    notifications_enabled = models.BooleanField('اعلان پیام جدید', default=True)
    last_seen = models.DateTimeField(null=True, blank=True, editable=False)
    ostadyar_email = models.EmailField('ایمیل استادیار', unique=True, blank=True, editable=False)

    @property
    def is_professor(self):
        return self.role == self.PROFESSOR

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    def _make_email(self):
        base = self.username.lower()
        domain = settings.OSTADYAR_EMAIL_DOMAIN
        candidate, n = f'{base}@{domain}', 1
        while User.objects.filter(ostadyar_email=candidate).exclude(pk=self.pk).exists():
            n += 1
            candidate = f'{base}{n}@{domain}'
        return candidate

    def save(self, *args, **kwargs):
        if not self.ostadyar_email:
            self.ostadyar_email = self._make_email()
        super().save(*args, **kwargs)
