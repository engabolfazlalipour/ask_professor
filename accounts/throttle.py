from django.conf import settings
from django.core.cache import cache


def client_ip(request):
    if settings.BEHIND_PROXY:
        return request.META.get('HTTP_X_REAL_IP') or request.META.get('REMOTE_ADDR', '')
    return request.META.get('REMOTE_ADDR', '')


def _keys(request, username):
    return [f'login-fail:ip:{client_ip(request)}', f'login-fail:user:{username.strip().lower()[:150]}']


def is_blocked(request, username):
    # سقف IP بالاتر است تا چند کاربر پشت یک IP مشترک (مثلاً شبکه دانشگاه) هم‌دیگر را قفل نکنند
    ip_key, user_key = _keys(request, username)
    return (cache.get(user_key, 0) >= settings.LOGIN_MAX_FAILS
            or cache.get(ip_key, 0) >= settings.LOGIN_MAX_FAILS * 10)


def register_failure(request, username):
    for k in _keys(request, username):
        cache.add(k, 0, settings.LOGIN_LOCK_SECONDS)
        try:
            cache.incr(k)
        except ValueError:
            cache.set(k, 1, settings.LOGIN_LOCK_SECONDS)


def reset(request, username):
    cache.delete(_keys(request, username)[1])
