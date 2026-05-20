from django.db import models
from django.contrib.auth.models import User
from template.models import TemplateField


class UserGroup(models.Model):
    """
    A named group of users created by an admin.
    Templates are assigned to groups; users in the group get access.
    """
    name = models.CharField(max_length=100)
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='user_groups'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [['created_by', 'name']]
        ordering = ['name']

    def __str__(self):
        return self.name


class UserProfile(models.Model):
    """
    Links a regular (non-staff) user to the admin who created them.
    This allows each admin to see and manage only their own users.
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile'
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_users'
    )
    groups = models.ManyToManyField(
        UserGroup,
        blank=True,
        related_name='members'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['user__username']

    def __str__(self):
        return f"{self.user.username} (created by {self.created_by})"


class FieldPreset(models.Model):
    """Predefined values for template fields"""
    template_field = models.ForeignKey(
        TemplateField,
        on_delete=models.CASCADE,
        related_name='presets'
    )
    value = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['template_field', 'value']
        ordering = ['value']

    def __str__(self):
        return f"{self.template_field.name}: {self.value}"


class EmailAccount(models.Model):
    """
    An SMTP sender account configured by an admin.
    Each admin manages their own accounts — no cross-admin sharing.
    """
    PROVIDER_GMAIL   = 'gmail'
    PROVIDER_OUTLOOK = 'outlook'
    PROVIDER_CUSTOM  = 'custom'
    PROVIDER_CHOICES = [
        (PROVIDER_GMAIL,   'Gmail'),
        (PROVIDER_OUTLOOK, 'Outlook / Hotmail'),
        (PROVIDER_CUSTOM,  'Custom SMTP'),
    ]

    created_by    = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name='email_accounts',
        help_text='Admin who owns this account'
    )
    name          = models.CharField(max_length=100, help_text='Friendly label, e.g. "Company Gmail"')
    provider      = models.CharField(max_length=20, choices=PROVIDER_CHOICES, default=PROVIDER_GMAIL)
    smtp_host     = models.CharField(max_length=200, default='smtp.gmail.com')
    smtp_port     = models.PositiveIntegerField(default=587)
    use_tls       = models.BooleanField(default=True)
    username      = models.CharField(max_length=200, help_text='SMTP login (usually the Gmail address)')
    password      = models.CharField(max_length=500, help_text='App password or SMTP password')
    display_email = models.EmailField(help_text='Default From address shown in this account\'s picker option')
    sender_name   = models.CharField(max_length=100, blank=True, default='',
                                     help_text='Display name shown to recipients, e.g. "HR Department". If blank, the email address is used.')
    is_active     = models.BooleanField(default=True)
    created_at    = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.display_email})"


class EmailLog(models.Model):
    """Tracks every send attempt for a merged document."""
    merged_doc    = models.ForeignKey(
        'template.MergedDocument',
        on_delete=models.CASCADE,
        related_name='emails'
    )
    sent_by       = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='sent_emails'
    )
    account       = models.ForeignKey(
        EmailAccount,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='logs',
        help_text='Which SMTP account was used'
    )
    from_email    = models.EmailField(help_text='Address shown to recipient')
    to_email      = models.EmailField()
    subject       = models.CharField(max_length=255)
    body          = models.TextField()
    sent_at       = models.DateTimeField(auto_now_add=True)
    success         = models.BooleanField(default=True)
    error_message   = models.TextField(blank=True)
    edited_doc_html = models.TextField(blank=True, help_text='HTML snapshot of the document as sent')

    class Meta:
        ordering = ['-sent_at']

    def __str__(self):
        return f"Email to {self.to_email} at {self.sent_at.strftime('%Y-%m-%d %H:%M')}"


class EmailDraft(models.Model):
    """
    Persists a partially composed email (including edited document HTML)
    so the user can return to it later from any computer.
    One draft per user per merged document — saving overwrites the previous draft.
    """
    merged_doc        = models.ForeignKey(
        'template.MergedDocument',
        on_delete=models.CASCADE,
        related_name='drafts'
    )
    created_by        = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='email_drafts'
    )
    account_id        = models.CharField(max_length=20, blank=True)
    from_email        = models.EmailField(blank=True)
    to_email          = models.EmailField(blank=True)
    subject           = models.CharField(max_length=255, blank=True)
    body              = models.TextField(blank=True)
    attachment_format = models.CharField(max_length=10, default='docx')
    edited_doc_html   = models.TextField(blank=True)
    saved_at          = models.DateTimeField(auto_now=True)

    class Meta:
        # Only one draft per user per document
        unique_together = ['merged_doc', 'created_by']
        ordering = ['-saved_at']

    def __str__(self):
        return f"Draft for doc#{self.merged_doc_id} by {self.created_by.username}"