from django.conf import settings
from django.db import models
from django.utils import timezone

DEFAULT_WELCOME = 'سلام! سؤال یا مشکلتان را همین‌جا بنویسید؛ ادمین‌های سایت در اولین فرصت پاسخ می‌دهند.'


class SupportConfig(models.Model):
    """تنظیمات پشتیبانی (فقط یک رکورد). سوپریوزر در پنل مدیریت ادمین‌های پشتیبانی را انتخاب می‌کند."""
    agents = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name='+', verbose_name='ادمین‌های پشتیبانی',
        help_text='کاربرانی که در سایت به گفتگوهای پشتیبانی پاسخ می‌دهند (فقط کاربران «ادمین/staff» در لیست هستند).')
    welcome = models.TextField('پیام خوشامد', blank=True, default=DEFAULT_WELCOME,
                               help_text='بالای صفحه گفتگو به کاربر نشان داده می‌شود.')

    class Meta:
        verbose_name = verbose_name_plural = 'تنظیمات پشتیبانی'

    def __str__(self):
        return 'تنظیمات پشتیبانی'

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        return cls.objects.get_or_create(pk=1)[0]


class SupportChat(models.Model):
    """گفتگوی پشتیبانی هر کاربر (برای هر کاربر فقط یک گفتگوی پیوسته)."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='support_chat', verbose_name='کاربر')
    agent = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                              related_name='support_assigned', verbose_name='ادمین مسئول',
                              help_text='اگر خالی باشد، همه ادمین‌های پشتیبانی این گفتگو را می‌بینند.')
    created_at = models.DateTimeField('ایجاد', default=timezone.now)
    # تا اولین پیام خالی است؛ گفتگوهای خالی در صندوق ادمین‌ها نمایش داده نمی‌شوند
    updated_at = models.DateTimeField('آخرین پیام', null=True, blank=True, db_index=True, editable=False)

    class Meta:
        ordering = ['-updated_at']
        verbose_name = 'گفتگوی پشتیبانی'
        verbose_name_plural = 'گفتگوهای پشتیبانی'

    def __str__(self):
        return f'پشتیبانی — {self.user.display_name}'

    def add_message(self, sender, body):
        msg = SupportMessage.objects.create(chat=self, sender=sender, body=body,
                                            from_support=sender.pk != self.user_id)
        self.updated_at = msg.created_at
        self.save(update_fields=['updated_at'])
        from .push import notify_push
        notify_push(msg)
        return msg


class SupportMessage(models.Model):
    chat = models.ForeignKey(SupportChat, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    from_support = models.BooleanField('از طرف پشتیبانی', default=False)
    body = models.TextField('متن', max_length=2000)
    created_at = models.DateTimeField(default=timezone.now)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['created_at', 'id']
        verbose_name = 'پیام پشتیبانی'
        verbose_name_plural = 'پیام‌های پشتیبانی'

    def __str__(self):
        return f'پیام {self.pk} در گفتگوی {self.chat_id}'
