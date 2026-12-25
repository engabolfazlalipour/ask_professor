from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, OuterRef, Q, Subquery
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET

from .access import agent_chats, request_is_agent
from .forms import SupportMessageForm
from .models import SupportChat, SupportConfig, SupportMessage

MESSAGES_PER_MINUTE = 10


def _check_user(user):
    if user.is_professor and not user.is_approved:
        raise PermissionDenied


def _too_fast(chat, user):
    since = timezone.now() - timedelta(minutes=1)
    return chat.messages.filter(sender=user, created_at__gte=since).count() >= MESSAGES_PER_MINUTE


def _poll(request, chat, agent_view):
    after = request.GET.get('after', '0')
    after = int(after) if after.isdigit() else 0
    new = list(chat.messages.filter(pk__gt=after).select_related('sender'))
    # پیام‌های طرف مقابل خوانده می‌شوند: کاربر پیام پشتیبانی را می‌خواند و ادمین پیام کاربر را
    chat.messages.filter(pk__gt=after, is_read=False, from_support=not agent_view).update(is_read=True)
    html = ''.join(render_to_string('support/message.html', {'m': m, 'me': request.user, 'agent_view': agent_view},
                                    request=request) for m in new)
    return JsonResponse({'html': html, 'last_id': new[-1].pk if new else after})


def _render_chat(request, chat, form, agent_view):
    me = request.user
    chat.messages.filter(is_read=False, from_support=not agent_view).update(is_read=True)
    msgs = list(chat.messages.select_related('sender'))
    if agent_view:
        poll_url, back = reverse('support_agent_poll', args=[chat.pk]), 'support_agent_inbox'
    else:
        poll_url, back = reverse('support_poll'), None
    return render(request, 'support/chat.html', {
        'chat': chat, 'msgs': msgs, 'form': form, 'me': me, 'agent_view': agent_view,
        'last_id': msgs[-1].pk if msgs else 0, 'poll_url': poll_url, 'back': back,
        'welcome': SupportConfig.load().welcome})


@login_required
def chat(request):
    """صفحه گفتگوی کاربر با پشتیبانی (با اولین ورود ساخته می‌شود)."""
    user = request.user
    _check_user(user)
    if request_is_agent(request):
        return redirect('support_agent_inbox')
    chat_obj, _ = SupportChat.objects.get_or_create(user=user)
    form = SupportMessageForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        if _too_fast(chat_obj, user):
            form.add_error('body', 'پیام‌ها خیلی پشت‌سرهم فرستاده شد؛ لطفاً کمی بعد دوباره تلاش کنید.')
        else:
            chat_obj.add_message(user, form.cleaned_data['body'])
            return redirect('support_chat')
    return _render_chat(request, chat_obj, form, agent_view=False)


@login_required
@require_GET
def chat_poll(request):
    _check_user(request.user)
    chat_obj = get_object_or_404(SupportChat, user=request.user)
    return _poll(request, chat_obj, agent_view=False)


def _require_agent(request):
    if not request_is_agent(request):
        raise PermissionDenied


@login_required
def agent_inbox(request):
    _require_agent(request)
    q = request.GET.get('q', '').strip()
    only_unread = request.GET.get('f') == 'unread'
    last = SupportMessage.objects.filter(chat=OuterRef('pk')).order_by('-created_at', '-id')
    chats = (agent_chats(request.user).select_related('user', 'agent')
             .annotate(unread=Count('messages', filter=Q(messages__is_read=False, messages__from_support=False)),
                       last_body=Subquery(last.values('body')[:1])))
    if q:
        chats = chats.filter(Q(user__username__icontains=q) | Q(user__first_name__icontains=q)
                             | Q(user__last_name__icontains=q))
    if only_unread:
        chats = chats.filter(unread__gt=0)
    page = Paginator(chats.order_by('-updated_at'), 30).get_page(request.GET.get('page'))
    qs = request.GET.copy()
    qs.pop('page', None)
    return render(request, 'support/inbox.html', {'chats': page, 'page': page, 'q': q, 'only_unread': only_unread,
                                                  'qs_without_page': qs.urlencode()})


@login_required
def agent_chat(request, pk):
    _require_agent(request)
    chat_obj = get_object_or_404(agent_chats(request.user).select_related('user', 'agent'), pk=pk)
    form = SupportMessageForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        chat_obj.add_message(request.user, form.cleaned_data['body'])
        return redirect('support_agent_chat', pk=chat_obj.pk)
    return _render_chat(request, chat_obj, form, agent_view=True)


@login_required
@require_GET
def agent_poll(request, pk):
    _require_agent(request)
    chat_obj = get_object_or_404(agent_chats(request.user), pk=pk)
    return _poll(request, chat_obj, agent_view=True)
