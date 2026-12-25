from django.conf import settings
from django.db.models import Count, Q

from .models import Category, Ticket


def sidebar(request):
    """شمارنده‌های نوار کناری (نخوانده، ستاره‌دار، دسته‌ها) برای کاربر واردشده."""
    user = request.user
    if not user.is_authenticated or (user.is_professor and not user.is_approved):
        return {}
    p = 'professor' if user.is_professor else 'student'
    mine = Ticket.objects.filter(professor=user) if user.is_professor else Ticket.objects.filter(student=user)
    mine = mine.filter(**{f'{p}_deleted': False})
    active = mine.filter(**{f'{p}_archived': False})
    unread_q = Q(messages__is_read=False) & ~Q(messages__sender=user)
    unread_total = active.filter(unread_q).values('messages').count()
    starred = mine.filter(**{f'{p}_starred': True}).count()
    cat_filter = Q(**{f'tickets__{p}': user, f'tickets__{p}_archived': False, f'tickets__{p}_deleted': False,
                     'tickets__messages__is_read': False}) & ~Q(tickets__messages__sender=user)
    cats = list(Category.objects.filter(is_active=True).annotate(unread=Count('tickets__messages', filter=cat_filter)))
    match = request.resolver_match
    box = None
    if match and match.url_name in ('inbox', 'box'):
        box = match.kwargs.get('box', 'inbox')
    cat_id = request.GET.get('cat', '') if box else ''
    return {'vapid_key': settings.VAPID_PUBLIC_KEY, 'sb': {'unread': unread_total, 'starred': starred, 'cats': cats, 'box': box,
                   'cat_id': int(cat_id) if cat_id.isdigit() else None, 'p': p}}
