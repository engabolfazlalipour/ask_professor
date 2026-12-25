import jdatetime
from django import template
from django.utils import timezone

register = template.Library()
_DIGITS = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')


def _local(value):
    return timezone.localtime(value) if timezone.is_aware(value) else value


@register.filter
def fa(value):
    """ارقام لاتین را فارسی می‌کند."""
    return str(value).translate(_DIGITS)


@register.filter
def shamsi(value):
    """تاریخ میلادی -> شمسی، مثلاً ۱۴۰۵/۰۹/۲۶ - ۱۴:۳۰"""
    if not value:
        return ''
    return jdatetime.datetime.fromgregorian(datetime=_local(value)).strftime('%Y/%m/%d - %H:%M').translate(_DIGITS)


@register.filter
def shamsi_short(value):
    """امروز: ساعت، در غیر این صورت: تاریخ شمسی کوتاه."""
    if not value:
        return ''
    v = _local(value)
    if v.date() == timezone.localtime().date():
        return v.strftime('%H:%M').translate(_DIGITS)
    return jdatetime.date.fromgregorian(date=v.date()).strftime('%Y/%m/%d').translate(_DIGITS)


@register.simple_tag
def shamsi_year():
    """سال جاری شمسی با ارقام فارسی."""
    return str(jdatetime.date.today().year).translate(_DIGITS)