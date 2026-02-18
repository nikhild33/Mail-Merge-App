from django.contrib import admin
from .models import TemplateFile


# Register your models here.
@admin.register(TemplateFile)
class TemplateFileAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "file", "uploaded_at")
    