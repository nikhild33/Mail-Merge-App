from django.shortcuts import render
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, FileResponse
from .forms import RegisterForm, TemplateUploadForm
from .models import TemplateFile, TemplateField, MergedDocument, MergedField
from mailapp.models import FieldPreset
from mailapp.utils import extract_placeholders, merge_docx
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from django.urls import reverse
from django.core.files.storage import default_storage
import datetime
import tempfile
import os
import zipfile
import json
from django.core.files.base import ContentFile
from django.views.decorators.cache import never_cache

# Create your views here.

def handle_field_form(request, template):
    """Handle GET - show empty form"""
    placeholder_data = refresh_template_fields(template)
    return render(request, "fill_fields.html", {
        "template": template,
        "fields": template.fields.all(),
        "placeholders": placeholder_data
    })


def refresh_template_fields(template):
    """Regenerate template fields from placeholders"""
    placeholders = extract_placeholders(template.file.path)
    TemplateField.objects.filter(template=template).delete()
    
    placeholder_data = []
    for p in placeholders:
        display_name = p.replace("_", " ").title()
        TemplateField.objects.create(
            template=template,
            name=display_name
        )
        placeholder_data.append({
            'raw': p,
            'display': display_name
        })
    
    return placeholder_data


def generate_single_document(template, field_values):
    """Generate a single document and return it"""
    placeholders = extract_placeholders(template.file.path)
    field_values_clean = {p: field_values.get(p, "") for p in placeholders}
    
    # Generate file first
    output_path = tempfile.mktemp(prefix=f"merged_single_", suffix=".docx")
    merge_docx(template.file.path, field_values_clean, output_path)
    
    # Create merged document record with row_count = 1
    summary = " | ".join(list(field_values_clean.values())[:3])
    merged_doc = MergedDocument.objects.create(
        template=template,
        row_count=1,  # ✅ Single document
        summary=summary
    )
    
    # Save field values
    for name, value in field_values_clean.items():
        MergedField.objects.create(
            merged_doc=merged_doc,
            name=name.replace("_", " ").title(),
            value=value
        )
    
    # Attach file to database
    with open(output_path, "rb") as f:
        merged_doc.file.save(
            f"merged_{merged_doc.template.id}_{merged_doc.id}.docx",
            ContentFile(f.read())
        )
    merged_doc.save()
    
    # Return file for download
    response = FileResponse(
        open(output_path, 'rb'),
        as_attachment=True,
        filename=f"{template.name.replace('.docx', '')}_merged.docx"
    )
    
    return response


def generate_zip_documents(template, rows_data):
    """Generate multiple documents and return as ZIP"""
    placeholders = extract_placeholders(template.file.path)
    temp_files = []
    all_field_values = []
    summary_parts = []
    
    # Create temporary directory for files
    temp_dir = tempfile.mkdtemp()
    
    # Generate each document
    for idx, row in enumerate(rows_data, 1):
        field_values = {p: row.get(p, "") for p in placeholders}
        all_field_values.append(field_values)
        
        # Generate file
        output_path = tempfile.mktemp(prefix=f"merged_{idx}_", suffix=".docx")
        merge_docx(template.file.path, field_values, output_path)
        
        temp_files.append({
            'path': output_path,
            'name': f"{template.name.replace('.docx', '')}_{idx}.docx"
        })
        
        # Add to summary (first value from each row for preview)
        first_value = list(field_values.values())[0] if field_values else f"Row {idx}"
        summary_parts.append(first_value)
    
    # Create ZIP file
    zip_path = os.path.join(temp_dir, f"{template.name}_bulk.zip")
    
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for file_info in temp_files:
            zipf.write(file_info['path'], file_info['name'])
    
    # Create ONE merged document record with total row count
    summary = " | ".join(summary_parts[:3])  # First 3 rows as preview
    if len(summary_parts) > 3:
        summary += f" ... (+{len(summary_parts) - 3} more)"
    
    merged_doc = MergedDocument.objects.create(
        template=template,
        row_count=len(rows_data),  # ✅ Total number of documents merged
        summary=summary
    )
    
    # Save all field values
    for idx, field_values in enumerate(all_field_values, 1):
        for name, value in field_values.items():
            MergedField.objects.create(
                merged_doc=merged_doc,
                name=f"{name.replace('_', ' ').title()} (Row {idx})",
                value=value
            )
    
    # Attach ZIP file to the merged document
    with open(zip_path, "rb") as f:
        merged_doc.file.save(
            f"merged_{merged_doc.template.id}_{merged_doc.id}.zip",
            ContentFile(f.read())
        )
    merged_doc.save()
    
    # Clean up temp individual document files
    for file_info in temp_files:
        try:
            os.remove(file_info['path'])
        except:
            pass
    
    # Return ZIP file for download
    response = FileResponse(
        open(zip_path, 'rb'),
        as_attachment=True,
        filename=f"{template.name.replace('.docx', '')}_bulk.zip"
    )
    
    return response


def handle_merge_request(request, template):
    """Handle POST - create merged document(s) - single or bulk"""
    
    rows_data_json = request.POST.get('rows_data', None)
    
    if rows_data_json:
        rows_data = json.loads(rows_data_json)
        
        if len(rows_data) == 1:
            # Single row - return single file
            return generate_single_document(template, rows_data[0])
        else:
            # Multiple rows - return ZIP file
            return generate_zip_documents(template, rows_data)
    else:
        return redirect('fill_fields', template_id=template.id)


@login_required
def upload_template(request):
    if request.method == "POST":
        form = TemplateUploadForm(request.POST, request.FILES)

        if form.is_valid():
            uploaded_file = request.FILES.get("file")

            if not uploaded_file:
                messages.error(request, "No file selected")
                return redirect("upload_template")

            filename = uploaded_file.name.lower()

            if not filename.endswith(".docx"):
                messages.error(request, "Only .docx files are allowed")
                return redirect("upload_template")

            # Check duplicate for same user
            if TemplateFile.objects.filter(
                user=request.user,
                name=uploaded_file.name
            ).exists():
                messages.warning(request, f"You have already uploaded '{uploaded_file.name}'")
                return redirect("upload_template")

            template = form.save(commit=False)
            template.user = request.user
            template.save()

            messages.success(request, f"Template '{uploaded_file.name}' uploaded successfully!")
            return redirect("existing_template")

    else:
        form = TemplateUploadForm()

    return render(request, "upload_template.html", {"form": form})


@login_required
def existing_template(request):
    templates = TemplateFile.objects.filter(user=request.user).order_by("-id")
    return render(request, "existing_template.html", {"templates": templates})


def fill_fields(request, template_id):
    """Main view - delegates to helpers"""
    template = get_object_or_404(TemplateFile, id=template_id, user=request.user)
    
    if request.method == "POST":
        return handle_merge_request(request, template)
    
    return handle_field_form(request, template)