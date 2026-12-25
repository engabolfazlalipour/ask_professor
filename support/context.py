from .access import agent_chats, request_is_agent
from .models import SupportMessage


def support(request):
    """وضعیت پشتیبانی برای فوتر و هدر: ادمین بودن کاربر و تعداد پیام‌های نخوانده."""
    user = request.user
    if not user.is_authenticated:
        return {}
    agent = request_is_agent(request)
    if agent:
        n = SupportMessage.objects.filter(is_read=False, from_support=False, chat__in=agent_chats(user)).count()
    else:
        n = SupportMessage.objects.filter(is_read=False, from_support=True, chat__user=user).count()
    return {'is_support_agent': agent, 'support_unread': n}
