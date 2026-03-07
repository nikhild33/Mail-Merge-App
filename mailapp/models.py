from django.db import models
from django.contrib.auth.models import User
from django.core.files.storage import default_storage
from template.models import TemplateField

# Create your models here.




    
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