from django.shortcuts import render
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, FileResponse
from .forms import TemplateUploadForm
from .models import TemplateFile, TemplateField, MergedDocument, MergedField
from mailapp.models import FieldPreset
from mailapp.utils import extract_placeholders, merge_docx
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from django.urls import reverse
from django.utils.text import slugify
from django.core.files import File
from django.core.files.storage import default_storage
import datetime
import tempfile
import os
import json
from django.core.files.base import ContentFile
from django.views.decorators.cache import never_cache

# Shows the dynamic form for filling template fields (GET request)
# Regenerates fields from placeholders and sends them to the UI

def handle_field_form(request, template):
    """Handle GET - show empty form"""
    placeholder_data = refresh_template_fields(template)
    return render(request, "fill_fields.html", {
        "template": template,
        "fields": template.fields.all(),
        "placeholders": placeholder_data
    })


# Extracts placeholders from uploaded .docx file
# Deletes old TemplateField records
# Creates fresh TemplateField objects based on current placeholders
# Returns placeholder data for rendering

def refresh_template_fields(template):
    """Generate template fields without deleting existing ones"""
    placeholders = extract_placeholders(template.file.path)

    existing_fields = template.fields.values_list('name', flat=True)

    for p in placeholders:
        display_name = p.replace("_", " ").title()

        if display_name not in existing_fields:
            TemplateField.objects.create(
                template=template,
                name=display_name
            )

    return placeholders



# Generates ONE merged document
# Saves merged document record in DB
# Saves individual field values in MergedField
# Attaches generated file to DB
# Returns file as download response

def generate_single_document(template, field_values):
    """
    Generate a single merged document for a template.
    field_values: dict of {field_name: value} as submitted from HTML form.
    """
    # Extract placeholders from template
    placeholders = extract_placeholders(template.file.path)

    # Map placeholders to actual values submitted in form
    field_values_clean = {}
    for p in placeholders:
        # Use value from field_values; default to empty string if not provided
        field_values_clean[p] = field_values.get(p, "")

    # Create a temporary file for the merged doc
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".docx")
    temp_file.close()

    # Merge document (merge_docx only takes 2 args for single merge)
    merged_file_path = merge_docx(template.file.path, field_values_clean)

    # Save merged document record in DB
    merged_doc = MergedDocument.objects.create(
        template=template,
        row_count=1,
        summary=" | ".join(list(field_values_clean.values())[:3])
    )

    # Attach the merged file to FileField
    with open(merged_file_path, "rb") as f:
        merged_doc.file.save(
            f"merged_{merged_doc.template.id}_{merged_doc.id}.docx",
            ContentFile(f.read()),
            save=True
        )

    # Save individual field values
    for name, value in field_values_clean.items():
        MergedField.objects.create(
            merged_doc=merged_doc,
            name=name,
            value=value
        )

    # Return the file as download response
    from django.http import FileResponse
    return FileResponse(
        open(merged_file_path, "rb"),
        as_attachment=True,
        filename=f"{template.name.replace('.docx', '')}_merged.docx"
    )





def handle_merge_request(request, template):
    """Handle POST - create merged document (single only)"""
    
    rows_data_json = request.POST.get('rows_data', None)
    
    if rows_data_json:
        rows_data = json.loads(rows_data_json)

        if len(rows_data) >= 1:
            # Always use first row only
            return generate_single_document(template, rows_data[0])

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

            #  NEW PART — Extract & Save Fields
            placeholders = extract_placeholders(template.file.path)

            # Clear old fields if any (safe)
            template.fields.all().delete()

            for index, field_name in enumerate(placeholders):
                TemplateField.objects.create(
                    template=template,
                    name=field_name,
                    order=index
                )

            messages.success(request, f"Template '{uploaded_file.name}' uploaded successfully!")
            return redirect("existing_template")

    else:
        form = TemplateUploadForm()

    return render(request, "upload_template.html", {"form": form})

@login_required
def existing_template(request):
    templates = TemplateFile.objects.filter(user=request.user).order_by("-id")
    print(templates.count())  # check how many are returned
    return render(request, "existing_template.html", {"templates": templates})


# Main entry point for merging
# GET → show form
# POST → generate merge
@login_required
def fill_fields(request, template_id):
    """Main view - delegates to helpers"""
    template = get_object_or_404(TemplateFile, id=template_id, user=request.user)
    
    if request.method == "POST":
        return handle_merge_request(request, template)
    
    return handle_field_form(request, template)




@login_required
def multi_merge_category(request):
    categories = TemplateFile.objects.values_list('category', flat=True).distinct()
    return render(request, 'category.html', {
        'categories': categories
    })

@login_required
def multi_merge_templates(request):
    category = request.GET.get('category')
    templates = TemplateFile.objects.filter(category=category)

    return render(request, 'select_templates.html', {
        'templates': templates,
        'category': category
    })


@login_required
def multi_merge_load(request):
    template_ids = request.POST.getlist('templates') if 'generate' not in request.POST else request.POST.getlist('template_ids')
    templates = TemplateFile.objects.filter(id__in=template_ids)

    # STEP 1 → Show form
    if request.method == "POST" and "generate" not in request.POST:

        combined_fields = {}
        for template in templates:
            for field in template.fields.prefetch_related('presets').all():
                # Use field name as key to avoid duplicates
                combined_fields[field.name] = field  

        return render(request, 'fill_form.html', {
            'templates': templates,
            'fields': combined_fields.values(),  # deduplicated
            'template_ids': template_ids
        })

    # STEP 2 → Generate documents
    if request.method == "POST" and "generate" in request.POST:

        # Collect values for all unique fields from form once
        field_values = {}
        for field in set(f.name for t in templates for f in t.fields.all()):
            # Match HTML input names (raw_name)
            field_values[field] = request.POST.get(field, "")

        # Merge each template using the collected field values
        for template in templates:
            # Only pick fields belonging to this template
            data = {f.name: field_values[f.name] for f in template.fields.all()}

            merged_file_path = merge_docx(template.file.path, data)

            # Save MergedDocument
            merged_doc = MergedDocument.objects.create(
                template=template,
                row_count=1,
                summary=str(data)
            )

            # Attach file
            with open(merged_file_path, 'rb') as f:
                merged_doc.file.save(os.path.basename(merged_file_path), File(f), save=True)

            # Save field values
            for name, value in data.items():
                MergedField.objects.create(
                    merged_doc=merged_doc,
                    name=name,
                    value=value
                )

        return redirect('dashboard')