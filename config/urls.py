from django.conf import settings
from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path


def healthz(request):
    return HttpResponse('ok', content_type='text/plain')


urlpatterns = [
    path('healthz/', healthz, name='healthz'),
    path(settings.ADMIN_URL, admin.site.urls),
    path('', include('accounts.urls')),
    path('', include('support.urls')),
    path('', include('tickets.urls')),
]
