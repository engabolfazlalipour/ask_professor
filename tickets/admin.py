from django.contrib import admin

from .models import Category, Message, Ticket


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'order', 'is_active')
    list_editable = ('order', 'is_active')


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    readonly_fields = ('sender', 'body', 'attachment', 'original_name', 'created_at', 'is_read')
    can_delete = False


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ('id', 'subject', 'student', 'professor', 'category', 'status', 'updated_at')
    list_filter = ('status', 'category', 'professor')
    search_fields = ('subject', 'student__username', 'professor__username')
    inlines = [MessageInline]
