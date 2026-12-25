"""اعلان پیام‌های پشتیبانی (فقط وقتی گیرنده در سایت نیست)."""
import logging
import threading

from django.db import connection, transaction
from django.urls import reverse

from accounts.models import User
from tickets.push import push_enabled, send_to_user, user_is_present

from .models import SupportConfig, SupportMessage

log = logging.getLogger(__name__)


def _recipients(msg):
    chat = msg.chat
    if msg.from_support:
        return [chat.user]
    if chat.agent_id:
        return [chat.agent]
    ids = SupportConfig.agents.through.objects.values('user_id')
    return list(User.objects.filter(pk__in=ids, is_active=True).exclude(pk=chat.user_id))


def _send(msg_id):
    try:
        msg = SupportMessage.objects.select_related('chat__user', 'chat__agent', 'sender').get(pk=msg_id)
        for rcpt in _recipients(msg):
            if not rcpt.notifications_enabled or user_is_present(rcpt):
                continue
            if msg.from_support:
                title, url = 'پشتیبانی', reverse('support_chat')
            else:
                title, url = f'پشتیبانی — {msg.sender.display_name}', reverse('support_agent_chat', args=[msg.chat_id])
            send_to_user(rcpt, {'title': title, 'body': msg.body[:80], 'url': url, 'tag': f'support-{msg.pk}'})
    except Exception:
        log.exception('support push failed')


def _worker(msg_id):
    try:
        _send(msg_id)
    finally:
        connection.close()


def notify_push(msg):
    if not push_enabled():
        return
    transaction.on_commit(lambda: threading.Thread(target=_worker, args=(msg.pk,), daemon=True).start())
