import os

from django.conf import settings
from django.core.exceptions import ValidationError

ALLOWED_EXT = {'.pdf', '.png', '.jpg', '.jpeg', '.gif', '.txt', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx'}


def validate_attachment(f):
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in ALLOWED_EXT:
        raise ValidationError('این نوع فایل مجاز نیست. فرمت‌های مجاز: PDF، تصویر، متن و فایل‌های آفیس.')
    if f.size > settings.ATTACHMENT_MAX_MB * 1024 * 1024:
        raise ValidationError(f'حجم فایل نباید بیشتر از {settings.ATTACHMENT_MAX_MB} مگابایت باشد.')
