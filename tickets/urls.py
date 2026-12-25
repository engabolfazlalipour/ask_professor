from django.urls import path

from . import views

urlpatterns = [
    path('', views.inbox, {'box': 'inbox'}, name='inbox'),
    path('box/<slug:box>/', views.inbox, name='box'),
    path('new/', views.ticket_new, name='ticket_new'),
    path('t/<int:pk>/', views.ticket_detail, name='ticket_detail'),
    path('t/<int:pk>/poll/', views.ticket_poll, name='ticket_poll'),
    path('t/<int:pk>/toggle/<slug:field>/', views.ticket_toggle, name='ticket_toggle'),
    path('sw.js', views.service_worker, name='service_worker'),
    path('presence/ping/', views.presence_ping, name='presence_ping'),
    path('presence/leave/', views.presence_leave, name='presence_leave'),
    path('push/subscribe/', views.push_subscribe, name='push_subscribe'),
    path('push/unsubscribe/', views.push_unsubscribe, name='push_unsubscribe'),
    path('push/test/', views.push_test, name='push_test'),
    path('t/<int:pk>/delete/', views.ticket_delete, name='ticket_delete'),
    path('attachment/<int:pk>/', views.attachment, name='attachment'),
]
