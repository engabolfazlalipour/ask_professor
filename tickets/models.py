import os
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from .validators import validate_attachment


def attachment_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f'attachments/{uuid.uuid4().hex}{ext}'


class Category(models.Model):
    name = models.CharField('نام', max_length=60, unique=True)
    order = models.PositiveSmallIntegerField('ترتیب', default=0)
    is_active = models.BooleanField('فعال', default=True)

    class Meta:
        ordering = ['order', 'name']
        verbose_name = 'دسته‌بندی'
        verbose_name_plural = 'دسته‌بندی‌ها'

    def __str__(self):
        return self.name


class Ticket(models.Model):
    WAITING, ANSWERED = 'waiting', 'answered'
    STATUS = [(WAITING, 'منتظر پاسخ استاد'), (ANSWERED, 'پاسخ داده شد')]

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='tickets_created', verbose_name='دانشجو')
    professor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                  related_name='tickets_received', verbose_name='استاد',
                                  limit_choices_to={'role': 'professor'})
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='tickets', verbose_name='دسته‌بندی')
    subject = models.CharField('موضوع', max_length=200)
    status = models.CharField('وضعیت', max_length=10, choices=STATUS, default=WAITING)
    created_at = models.DateTimeField('تاریخ ثبت', default=timezone.now)
    updated_at = models.DateTimeField('آخرین فعالیت', default=timezone.now, db_index=True)
    student_starred = models.BooleanField(default=False)
    professor_starred = models.BooleanField(default=False)
    student_archived = models.BooleanField(default=False)
    professor_archived = models.BooleanField(default=False)
    student_deleted = models.BooleanField(default=False)
    professor_deleted = models.BooleanField(default=False)

    class Meta:
        ordering = ['-updated_at']
        verbose_name = 'تیکت'
        verbose_name_plural = 'تیکت‌ها'

    def __str__(self):
        return f'#{self.pk} {self.subject}'

    def other_party(self, user):
        return self.professor if user.pk == self.student_id else self.student

    def add_message(self, sender, body, attachment=None):
        """ثبت پیام. تیکت هرگز بسته نمی‌شود؛ پیام جدید آن را دوباره به صندوق هر دو طرف می‌آورد."""
        msg = Message(ticket=self, sender=sender, body=body)
        if attachment:
            msg.original_name = os.path.basename(attachment.name)[:200]
            msg.attachment = attachment
        msg.save()
        self.status = self.WAITING if sender.pk == self.student_id else self.ANSWERED
        self.updated_at = msg.created_at
        self.student_archived = self.professor_archived = False
        # اگر گیرنده تیکت را قبلاً حذف کرده بود، پیام جدید آن را دوباره به صندوقش برمی‌گرداند
        if sender.pk == self.student_id:
            self.professor_deleted = False
        else:
            self.student_deleted = False
        self.save(update_fields=['status', 'updated_at', 'student_archived', 'professor_archived',
                                 'student_deleted', 'professor_deleted'])
        from .push import notify_push
        notify_push(msg)
        return msg


class Message(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    body = models.TextField('متن', max_length=5000)
    attachment = models.FileField('پیوست', upload_to=attachment_path, blank=True, validators=[validate_attachment])
    original_name = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return f'پیام {self.pk} در تیکت {self.ticket_id}'


class PushSubscription(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='push_subscriptions')
    endpoint = models.TextField(unique=True)
    p256dh = models.CharField(max_length=255)
    auth = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
