from django.contrib import admin
from django.db.models import Count, Q
from django.shortcuts import redirect
from django.urls import reverse

from accounts.models import User

from .models import SupportChat, SupportConfig, SupportMessage


@admin.register(SupportConfig)
class SupportConfigAdmin(admin.ModelAdmin):
    """فقط یک رکورد: ادمین‌های پشتیبانی را اینجا انتخاب کنید."""
    filter_horizontal = ('agents',)

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == 'agents':
            kwargs['queryset'] = User.objects.filter(Q(is_staff=True) | Q(is_superuser=True), is_active=True)
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj = SupportConfig.load()
        return redirect(reverse('admin:support_supportconfig_change', args=[obj.pk]))


class SupportMessageInline(admin.TabularInline):
    model = SupportMessage
    extra = 0
    fields = ('sender', 'from_support', 'body', 'created_at', 'is_read')
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(SupportChat)
class SupportChatAdmin(admin.ModelAdmin):
    list_display = ('user', 'agent', 'messages_count', 'updated_at')
    list_editable = ('agent',)
    list_filter = ('agent',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name')
    readonly_fields = ('user', 'created_at', 'updated_at')
    inlines = [SupportMessageInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_n=Count('messages'))

    @admin.display(description='تعداد پیام', ordering='_n')
    def messages_count(self, obj):
        return obj._n

    def has_add_permission(self, request):
        return False

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'agent':
            ids = SupportConfig.agents.through.objects.values('user_id')
            kwargs['queryset'] = User.objects.filter(pk__in=ids)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
