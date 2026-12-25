from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class RoleUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (('سامانه', {'fields': ('role', 'is_approved', 'student_id', 'porseman_email')}),)
    add_fieldsets = UserAdmin.add_fieldsets + ((None, {'fields': ('role', 'is_approved')}),)
    readonly_fields = ('porseman_email',)
    list_display = ('username', 'first_name', 'last_name', 'role', 'is_approved', 'porseman_email')
    list_filter = ('role', 'is_approved')
    search_fields = ('username', 'first_name', 'last_name', 'student_id', 'porseman_email')
    actions = ['approve']

    @admin.action(description='تأیید کاربران انتخاب‌شده')
    def approve(self, request, queryset):
        n = queryset.update(is_approved=True)
        self.message_user(request, f'{n} کاربر تأیید شد.', messages.SUCCESS)
