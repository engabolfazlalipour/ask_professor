import json
import mimetypes
from datetime import timedelta
from urllib.parse import urlparse

from django.conf import settings
from django.contrib import messages as flash
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, OuterRef, Q, Subquery
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.http import content_disposition_header, url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from .forms import MessageForm, ProfessorTicketForm, TicketForm
from .models import Category, Message, PushSubscription, Ticket
from .push import push_enabled, send_to_user

BOXES = {'inbox': 'صندوق تیکت‌ها', 'unread': 'نخوانده', 'starred': 'ستاره‌دار', 'archived': 'آرشیو'}
TICKETS_PER_HOUR = 10


def _prefix(user):
    return 'professor' if user.is_professor else 'student'


def _check_user(user):
    if user.is_professor and not user.is_approved:
        raise PermissionDenied


def _get_ticket(user, pk):
    """فقط دانشجوی صاحب تیکت و استاد مقصد؛ برای بقیه ۴۰۴ (وجود تیکت لو نمی‌رود)."""
    _check_user(user)
    t = get_object_or_404(Ticket.objects.select_related('student', 'professor', 'category'), pk=pk)
    if user.pk not in (t.student_id, t.professor_id):
        raise Http404
    if getattr(t, f'{_prefix(user)}_deleted'):
        raise Http404
    return t


@login_required
def inbox(request, box='inbox'):
    if box not in BOXES:
        raise Http404
    user = request.user
    _check_user(user)
    p = _prefix(user)
    last_body = Message.objects.filter(ticket=OuterRef('pk')).order_by('-created_at', '-id').values('body')[:1]
    qs = (Ticket.objects.filter(**({'professor': user} if user.is_professor else {'student': user}))
          .select_related('student', 'professor', 'category')
          .annotate(unread=Count('messages', filter=Q(messages__is_read=False) & ~Q(messages__sender=user)),
                    last_body=Subquery(last_body)))
    qs = qs.filter(**{f'{p}_deleted': False, f'{p}_archived': box == 'archived'})
    if box == 'starred':
        qs = qs.filter(**{f'{p}_starred': True})
    if box == 'unread':
        qs = qs.filter(unread__gt=0)

    q = request.GET.get('q', '').strip()[:100]
    if q:
        qs = qs.filter(Q(subject__icontains=q) | Q(student__first_name__icontains=q) | Q(student__last_name__icontains=q)
                       | Q(professor__first_name__icontains=q) | Q(professor__last_name__icontains=q)
                       | Q(student__username__icontains=q)
                       | Q(pk__in=Message.objects.filter(body__icontains=q).values('ticket_id')))
    cat = request.GET.get('cat', '')
    if cat.isdigit():
        qs = qs.filter(category_id=int(cat))
    status = request.GET.get('status', '')
    if status in (Ticket.WAITING, Ticket.ANSWERED):
        qs = qs.filter(status=status)

    grouped = user.is_professor
    qs = qs.order_by('category__order', 'category__name', '-updated_at') if grouped else qs.order_by('-updated_at')
    page = Paginator(qs, 20).get_page(request.GET.get('page'))
    tickets = list(page.object_list)
    for t in tickets:
        t.starred = getattr(t, f'{p}_starred')
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'tickets/inbox.html', {
        'tickets': tickets, 'page': page, 'box': box, 'box_title': BOXES[box], 'q': q, 'cat': cat, 'status': status,
        'grouped': grouped, 'statuses': Ticket.STATUS, 'qs_without_page': params.urlencode(),
        'categories': Category.objects.filter(is_active=True)})


@login_required
def ticket_new(request):
    user = request.user
    _check_user(user)
    form = (ProfessorTicketForm if user.is_professor else TicketForm)(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        first_sender = Message.objects.filter(ticket=OuterRef('pk')).order_by('created_at', 'id').values('sender_id')[:1]
        recent = (Ticket.objects.filter(created_at__gte=timezone.now() - timedelta(hours=1))
                  .annotate(first_sender=Subquery(first_sender)).filter(first_sender=user).count())
        if recent >= TICKETS_PER_HOUR:
            form.add_error(None, 'تعداد گفتگوهای جدید این ساعت به سقف رسیده است. کمی بعد دوباره تلاش کنید.')
        else:
            cd = form.cleaned_data
            student = cd['student'] if user.is_professor else user
            professor = user if user.is_professor else cd['professor']
            with transaction.atomic():
                t = Ticket.objects.create(student=student, professor=professor, category=cd['category'],
                                          subject=cd['subject'])
                t.add_message(user, cd['body'], cd.get('attachment'))
            flash.success(request, 'پیام ارسال شد.' if user.is_professor else 'تیکت ثبت شد.')
            return redirect('ticket_detail', pk=t.pk)
    return render(request, 'tickets/new.html', {'form': form})


@login_required
def ticket_detail(request, pk):
    user = request.user
    t = _get_ticket(user, pk)
    form = MessageForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        cd = form.cleaned_data
        t.add_message(user, cd['body'], cd.get('attachment'))
        return redirect('ticket_detail', pk=t.pk)
    t.messages.filter(is_read=False).exclude(sender=user).update(is_read=True)
    msgs = list(t.messages.select_related('sender'))
    p = _prefix(user)
    return render(request, 'tickets/detail.html', {
        't': t, 'msgs': msgs, 'form': form, 'me': user, 'last_id': msgs[-1].pk if msgs else 0,
        'starred': getattr(t, f'{p}_starred'), 'archived': getattr(t, f'{p}_archived'),
        'other': t.other_party(user)})


@login_required
@require_GET
def ticket_poll(request, pk):
    user = request.user
    t = _get_ticket(user, pk)
    after = request.GET.get('after', '0')
    after = int(after) if after.isdigit() else 0
    new = list(t.messages.filter(pk__gt=after).select_related('sender'))
    t.messages.filter(pk__gt=after, is_read=False).exclude(sender=user).update(is_read=True)
    html = ''.join(render_to_string('partials/message.html', {'m': m, 'me': user}, request=request) for m in new)
    return JsonResponse({'html': html, 'last_id': new[-1].pk if new else after})


@login_required
@require_POST
def ticket_toggle(request, pk, field):
    if field not in ('starred', 'archived'):
        raise Http404
    t = _get_ticket(request.user, pk)
    attr = f'{_prefix(request.user)}_{field}'
    setattr(t, attr, not getattr(t, attr))
    t.save(update_fields=[attr])
    nxt = request.POST.get('next', '')
    if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        nxt = 'inbox'
    return redirect(nxt)


@login_required
@require_POST
def ticket_delete(request, pk):
    """حذف تیکت فقط برای خود کاربر؛ برای طرف مقابل باقی می‌ماند."""
    t = _get_ticket(request.user, pk)
    attr = f'{_prefix(request.user)}_deleted'
    setattr(t, attr, True)
    t.save(update_fields=[attr])
    flash.success(request, 'تیکت فقط برای شما حذف شد.')
    nxt = request.POST.get('next', '')
    if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        nxt = 'inbox'
    return redirect(nxt)


@login_required
def attachment(request, pk):
    m = get_object_or_404(Message.objects.select_related('ticket'), pk=pk)
    _check_user(request.user)
    t = m.ticket
    if request.user.pk not in (t.student_id, t.professor_id) or not m.attachment:
        raise Http404
    if getattr(t, f'{_prefix(request.user)}_deleted'):
        raise Http404
    name = m.original_name or 'attachment'
    if settings.USE_X_ACCEL_REDIRECT:
        resp = HttpResponse(content_type=mimetypes.guess_type(name)[0] or 'application/octet-stream')
        resp['X-Accel-Redirect'] = '/protected-media/' + m.attachment.name
        resp['Content-Disposition'] = content_disposition_header(True, name)
    else:
        resp = FileResponse(m.attachment.open('rb'), as_attachment=True, filename=name)
    resp['X-Content-Type-Options'] = 'nosniff'
    return resp


# ---------- حضور کاربر و اعلان ویندوز (Push) ----------
PUSH_HOSTS = ('fcm.googleapis.com', 'push.services.mozilla.com', 'push.apple.com', 'notify.windows.com')


def _valid_endpoint(url):
    """فقط آدرس سرویس‌های اعلان مرورگرها (جلوگیری از SSRF)."""
    if not isinstance(url, str) or len(url) > 2000:
        return False
    u = urlparse(url)
    host = (u.hostname or '').lower()
    return u.scheme == 'https' and any(host == h or host.endswith('.' + h) for h in PUSH_HOSTS)


@require_GET
def service_worker(request):
    resp = FileResponse(open(settings.BASE_DIR / 'static' / 'js' / 'sw.js', 'rb'), content_type='application/javascript')
    resp['Service-Worker-Allowed'] = '/'
    resp['Cache-Control'] = 'no-cache'
    return resp


@login_required
@require_POST
def presence_ping(request):
    get_user_model().objects.filter(pk=request.user.pk).update(last_seen=timezone.now())
    return JsonResponse({'ok': True})


@login_required
@require_POST
def presence_leave(request):
    get_user_model().objects.filter(pk=request.user.pk).update(last_seen=None)
    return JsonResponse({'ok': True})


@login_required
@require_POST
def push_subscribe(request):
    _check_user(request.user)
    try:
        d = json.loads(request.body)
        endpoint, p256dh, auth = d['endpoint'], d['keys']['p256dh'], d['keys']['auth']
    except (ValueError, KeyError, TypeError):
        return JsonResponse({'ok': False}, status=400)
    if not _valid_endpoint(endpoint) or not isinstance(p256dh, str) or not isinstance(auth, str):
        return JsonResponse({'ok': False}, status=400)
    PushSubscription.objects.update_or_create(endpoint=endpoint, defaults={
        'user': request.user, 'p256dh': p256dh[:255], 'auth': auth[:255]})
    return JsonResponse({'ok': True})


@login_required
@require_POST
def push_unsubscribe(request):
    try:
        endpoint = json.loads(request.body).get('endpoint', '')
    except (ValueError, AttributeError):
        return JsonResponse({'ok': False}, status=400)
    PushSubscription.objects.filter(user=request.user, endpoint=endpoint).delete()
    return JsonResponse({'ok': True})


@login_required
@require_POST
def push_test(request):
    _check_user(request.user)
    if not push_enabled():
        return JsonResponse({'sent': 0, 'failed': 0, 'error': 'no_keys'})
    sent, failed = send_to_user(request.user, {
        'title': 'تست اعلان', 'body': 'اگر این را می‌بینی، اعلان کار می‌کند.',
        'url': reverse('settings'), 'tag': 'test', 'force': True})
    return JsonResponse({'sent': sent, 'failed': failed})
