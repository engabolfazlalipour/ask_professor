from django.db.models import Q

from .models import SupportChat, SupportConfig


def is_agent(user):
    if not user.is_authenticated or not user.is_active:
        return False
    return SupportConfig.agents.through.objects.filter(user_id=user.pk).exists()


def request_is_agent(request):
    """نتیجه را در همان درخواست نگه می‌دارد تا کوئری تکراری نخورد."""
    if not hasattr(request, '_support_agent'):
        request._support_agent = is_agent(request.user)
    return request._support_agent


def agent_chats(user):
    """گفتگوهایی که این ادمین می‌تواند ببیند: واگذارشده به خودش یا بدون ادمین مسئول (بدون گفتگوی خالی و گفتگوی خودش)."""
    return (SupportChat.objects.filter(Q(agent=user) | Q(agent__isnull=True), updated_at__isnull=False)
            .exclude(user=user))
