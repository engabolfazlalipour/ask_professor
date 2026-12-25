"""اعلان ویندوز (Web Push). فقط وقتی فرستاده می‌شود که کاربر در سایت نباشد."""
import json
import logging
import threading

from django.conf import settings
from django.db import connection, transaction
from django.urls import reverse
from django.utils import timezone

from .models import PushSubscription

log = logging.getLogger(__name__)


def push_enabled():
    return bool(settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY)


def send_to_user(user, payload, timeout=10):
    from pywebpush import WebPushException, webpush
    sent = failed = 0
    data = json.dumps(payload)
    for sub in PushSubscription.objects.filter(user=user):
        try:
            webpush(subscription_info={'endpoint': sub.endpoint, 'keys': {'p256dh': sub.p256dh, 'auth': sub.auth}},
                    data=data, vapid_private_key=settings.VAPID_PRIVATE_KEY,
                    vapid_claims={'sub': 'mailto:' + settings.VAPID_CLAIM_EMAIL}, ttl=86400, timeout=timeout)
            sent += 1
        except WebPushException as e:
            failed += 1
            code = getattr(getattr(e, 'response', None), 'status_code', None)
            if code in (404, 410):
                sub.delete()
            else:
                log.warning('push failed: %s', e)
        except Exception as e:
            failed += 1
            log.warning('push error: %s', e)
    return sent, failed


def user_is_present(user):
    return bool(user.last_seen and (timezone.now() - user.last_seen).total_seconds() < settings.PRESENCE_SECONDS)


def _send_for_message(msg_id):
    from .models import Message
    try:
        msg = Message.objects.select_related('ticket__student', 'ticket__professor', 'sender').get(pk=msg_id)
        t = msg.ticket
        rcpt = t.professor if msg.sender_id == t.student_id else t.student
        if getattr(t, 'professor_deleted' if rcpt.pk == t.professor_id else 'student_deleted'):
            return
        if not rcpt.notifications_enabled or user_is_present(rcpt):
            return
        send_to_user(rcpt, {'title': f'{msg.sender.display_name} — {t.subject}', 'body': msg.body[:80],
                            'url': reverse('ticket_detail', args=[t.pk]), 'tag': f'msg-{msg.pk}'})
    except Exception:
        log.exception('push failed')


def _worker(msg_id):
    try:
        _send_for_message(msg_id)
    finally:
        connection.close()


def notify_push(msg):
    """بعد از ثبت پیام، در پس‌زمینه اعلان می‌فرستد تا درخواست کاربر کند نشود."""
    if not push_enabled():
        return
    transaction.on_commit(lambda: threading.Thread(target=_worker, args=(msg.pk,), daemon=True).start())
