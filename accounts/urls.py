from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path('login/', views.ThrottledLoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('settings/', views.settings_view, name='settings'),
    path('signup/', views.signup, name='signup'),
    path('signup/student/', views.signup_student, name='signup_student'),
    path('signup/professor/', views.signup_professor, name='signup_professor'),
    path('signup/pending/', views.signup_pending, name='signup_pending'),
]
