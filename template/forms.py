from django import forms
from .models import TemplateFile,Category





class TemplateUploadForm(forms.ModelForm):
    class Meta:
        model = TemplateFile
        fields = ["name","file"]