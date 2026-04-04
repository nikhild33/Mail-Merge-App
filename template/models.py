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

    class Meta:
        unique_together = [['user', 'name']]  # ← Add this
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
    """Admin assigns specific templates to specific users"""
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