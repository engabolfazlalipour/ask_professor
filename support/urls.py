from django.urls import path

from . import views

urlpatterns = [
    path('support/', views.chat, name='support_chat'),
    path('support/poll/', views.chat_poll, name='support_poll'),
    path('support/agent/', views.agent_inbox, name='support_agent_inbox'),
    path('support/agent/<int:pk>/', views.agent_chat, name='support_agent_chat'),
    path('support/agent/<int:pk>/poll/', views.agent_poll, name='support_agent_poll'),
]
