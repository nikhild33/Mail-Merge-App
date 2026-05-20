from django.contrib import admin
from .models import FieldPreset, EmailAccount, EmailLog, UserGroup


@admin.register(UserGroup)
class UserGroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'created_by', 'created_at')
    search_fields = ('name',)


@admin.register(EmailAccount)
class EmailAccountAdmin(admin.ModelAdmin):
    list_display  = ('name', 'provider', 'display_email', 'smtp_host', 'smtp_port', 'is_active')
    list_filter   = ('provider', 'is_active')
    search_fields = ('name', 'display_email', 'username')
    fieldsets = (
        ('Identity', {'fields': ('name', 'provider', 'display_email', 'is_active')}),
        ('SMTP', {'fields': ('smtp_host', 'smtp_port', 'use_tls', 'username', 'password')}),
    )


@admin.register(EmailLog)
class EmailLogAdmin(admin.ModelAdmin):
    list_display  = ('from_email', 'to_email', 'subject', 'sent_at', 'success', 'sent_by')
    list_filter   = ('success', 'account')
    search_fields = ('from_email', 'to_email', 'subject')
    readonly_fields = ('sent_at',)


@admin.register(FieldPreset)
class FieldPresetAdmin(admin.ModelAdmin):
    list_display = ('template_field', 'value')