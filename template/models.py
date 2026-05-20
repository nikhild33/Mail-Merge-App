from django.db import models

# Create your models here.
from django.core.files.storage import default_storage
from django.contrib.auth.models import User



class Category(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)

    class Meta:
        unique_together = [['user', 'name']]
        ordering = ['name']

    def __str__(self):
        return self.name

class TemplateFile(models.Model):


    user = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    category = models.ForeignKey(Category,on_delete=models.SET_NULL,null=True,related_name='templates')
    file = models.FileField(upload_to="templates/")
    uploaded_at = models.DateTimeField(auto_now_add=True)
    assigned_to_all = models.BooleanField(default=False)
    output_prefix = models.CharField(max_length=100, blank=True, default='')  # Custom filename prefix  # Visible to ALL regular users
    is_archived = models.BooleanField(default=False, help_text='Soft-delete: hides from active templates but preserves data and assignments')

    class Meta:
        unique_together = [['user', 'name']]
        ordering = ['-uploaded_at']

    def __str__(self):
        return self.name or self.file.name



class TemplateField(models.Model):
    """Fields/placeholders found in a template"""
    template = models.ForeignKey(TemplateFile, on_delete=models.CASCADE,related_name='fields')
    name = models.CharField(max_length=255)  # Human-readable field name
    order = models.IntegerField(default=0)
    
    class Meta:
        ordering = ['order', 'name']
    
    def __str__(self):
        return f"{self.template.name} - {self.name}"


# -----------------------------------------------------------------------
# Connected Templates — Group Models
# -----------------------------------------------------------------------

class TemplateGroup(models.Model):
    """
    A named group that connects multiple templates in sequence.
    e.g. 'Interview Process 2026' → Template1: Invite, Template2: Welcome Letter
    Created by admin only.
    """
    name = models.CharField(max_length=255, help_text='e.g. Interview Process Q2 2026')
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='template_groups'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    def ordered_templates(self):
        """Returns templates in their defined sequence order."""
        return [m.template for m in self.members.select_related('template').order_by('order')]

    def next_template(self, current_template):
        """Given current template, returns the next one in the group or None."""
        members = list(self.members.order_by('order'))
        for i, m in enumerate(members):
            if m.template_id == current_template.id:
                if i + 1 < len(members):
                    return members[i + 1].template
        return None


class TemplateGroupMember(models.Model):
    """
    Links a TemplateFile to a TemplateGroup with a sequence order.
    order=1 → first template, order=2 → second, etc.
    """
    group = models.ForeignKey(TemplateGroup, on_delete=models.CASCADE, related_name='members')
    template = models.ForeignKey(TemplateFile, on_delete=models.CASCADE, related_name='group_memberships')
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['order']
        unique_together = [['group', 'template'], ['group', 'order']]

    def __str__(self):
        return f"{self.group.name} — Step {self.order}: {self.template.name}"


# -----------------------------------------------------------------------

class MergedDocument(models.Model):
    """Tracks each document generation"""
    template = models.ForeignKey(
        TemplateFile,
        on_delete=models.CASCADE,
        related_name='merged_documents'
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_merges'
    )
    # If this doc was generated as part of a connected template group
    group = models.ForeignKey(
        TemplateGroup,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='merged_documents'
    )
    # The Step 1 document this was generated from via Next Template
    source_doc = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='next_docs'
    )
    file = models.FileField(upload_to='merged_documents/')
    row_count = models.IntegerField(default=1)
    summary = models.TextField(blank=True)  # Preview of field values
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Merged from {self.template.name} on {self.created_at.strftime('%Y-%m-%d')}"
    
    def delete(self, *args, **kwargs):
        # Clean up file when deleting record
        if self.file:
            try:
                default_storage.delete(self.file.path)
            except Exception:
                pass
        super().delete(*args, **kwargs)

class MergedField(models.Model):
    """Stores the actual text values used in each merge"""
    merged_doc = models.ForeignKey(
        MergedDocument,
        on_delete=models.CASCADE,
        related_name='fields'
    )
    name = models.CharField(max_length=255)
    value = models.TextField()  # All values stored as text
    
    class Meta:
        ordering = ['name']
    
    def __str__(self):
        return f"{self.name}: {self.value[:50]}"


class TemplateAssignment(models.Model):
    """Admin assigns specific templates to specific users (legacy - kept for migration)"""
    template = models.ForeignKey(
        TemplateFile,
        on_delete=models.CASCADE,
        related_name='assignments'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='assigned_templates'
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['template', 'user']
        ordering = ['-assigned_at']

    def __str__(self):
        return f"{self.template.name} -> {self.user.username}"


class GroupTemplateAssignment(models.Model):
    """Admin assigns specific templates to user groups"""
    template = models.ForeignKey(
        TemplateFile,
        on_delete=models.CASCADE,
        related_name='group_assignments'
    )
    # Import lazily to avoid circular import; stored as string ref
    group = models.ForeignKey(
        'mailapp.UserGroup',
        on_delete=models.CASCADE,
        related_name='template_assignments'
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['template', 'group']
        ordering = ['-assigned_at']

    def __str__(self):
        return f"{self.template.name} -> Group: {self.group.name}"