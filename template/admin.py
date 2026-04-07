from django.contrib import admin
from .models import TemplateFile, TemplateField, MergedDocument, MergedField

# Register your models here.
@admin.register(TemplateFile)
class TemplateFileAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "file", "uploaded_at")

@admin.register(MergedDocument)
class MergedDocumentAdmin(admin.ModelAdmin):
    list_display = ('template', 'created_at', 'row_count')
    list_filter = ('template',)

@admin.register(MergedField)
class MergedFieldAdmin(admin.ModelAdmin):
    list_display = ('name', 'merged_doc')

@admin.register(TemplateField)
class TemplateAdmin(admin.ModelAdmin):
    list_display=('template','name','order')