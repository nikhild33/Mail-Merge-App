from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, FileResponse
from .forms import RegisterForm
from template.models import TemplateFile, TemplateField, MergedDocument, MergedField
from .models import FieldPreset
from .utils import extract_placeholders, merge_docx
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


def register_view(request):
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("dashboard")
    else:
        form = RegisterForm()
    return render(request, "register.html", {"form": form})


# def login_view(request):
#     if request.method == "POST":
#         form = AuthenticationForm(request, data=request.POST)
#         if form.is_valid():
#             user = form.get_user()
#             login(request, user)
#             return redirect("dashboard")
#     else:
#         form = AuthenticationForm()
#     return render(request, "login.html", {"form": form})

@never_cache
@login_required
def dashboard(request):
    return render(request, "dashboard.html")


# def logout_view(request):
#     logout(request)
#     return redirect("login")










def delete_template(request, pk):
    template = get_object_or_404(TemplateFile, pk=pk, user=request.user)
    template.delete()
    messages.success(request, "Template deleted successfully")
    return redirect('existing_template')


@login_required
def merge_history(request):
    """View all merged documents for the current user with filtering"""
    merged_docs = MergedDocument.objects.filter(
        template__user=request.user
    ).select_related('template').prefetch_related('fields')
    
    template = None
    template_id = request.GET.get('template')
    if template_id:
        template = get_object_or_404(TemplateFile, id=template_id, user=request.user)
        merged_docs = merged_docs.filter(template=template)
    
    # Get available fields for filtering (ONLY CHANGE HERE)
    if template:
        available_fields = TemplateField.objects.filter(
            template=template
        ).values_list('name', flat=True)
    else:
        available_fields = TemplateField.objects.filter(
            template__user=request.user
        ).values_list('name', flat=True).distinct()
    
    available_fields = sorted(list(available_fields))
    
    # Apply field-based filtering
    search_field = request.GET.get('search_field')
    search_value = request.GET.get('search_value')
    
    if search_field and search_value:
        matching_doc_ids = MergedField.objects.filter(
            merged_doc__template__user=request.user,
            name__icontains=search_field,
            value__icontains=search_value
        ).values_list('merged_doc_id', flat=True).distinct()
        
        merged_docs = merged_docs.filter(id__in=matching_doc_ids)
    
    # Calculate total files count
    total_files = sum(doc.row_count for doc in merged_docs)
    
    return render(request, 'merge_history.html', {
        'merged_docs': merged_docs,
        'template': template,
        'total_files': total_files,
        'available_fields': available_fields,
        'search_field': search_field,
        'search_value': search_value,
    })

@login_required
def merge_history_detail(request, doc_id):
    """View details of a specific merged document or ZIP contents"""
    import zipfile
    
    merged_doc = get_object_or_404(
        MergedDocument,
        id=doc_id,
        template__user=request.user
    )
    
    # Check if it's a ZIP file
    is_zip = False
    zip_files = []
    
    if merged_doc.file:
        is_zip = merged_doc.file.name.endswith('.zip')
        
        if is_zip:
            try:
                with zipfile.ZipFile(merged_doc.file.path, 'r') as zip_file:
                    for idx, file_info in enumerate(zip_file.filelist):
                        if not file_info.is_dir():
                            zip_files.append({
                                'index': idx,
                                'name': file_info.filename,
                                'size': file_info.file_size,
                            })
            except Exception as e:
                messages.error(request, f"Error reading ZIP file: {str(e)}")
    
    # Get the template_id for filtering - always use the document's template
    filter_template_id = merged_doc.template.id
    
    return render(request, 'merge_history_detail.html', {
        'doc': merged_doc,
        'is_zip': is_zip,
        'zip_files': zip_files,
        'filter_template_id': filter_template_id,
    })



@login_required
def download_merged_document(request, doc_id):
    """Download a previously generated document"""
    merged_doc = get_object_or_404(
        MergedDocument,
        id=doc_id,
        template__user=request.user
    )
    
    if not merged_doc.file:
        messages.error(request, "File not found")
        return redirect('merge_history')
    
    try:
        # Determine file extension
        file_path = merged_doc.file.path
        if file_path.endswith('.zip'):
            filename = f"{merged_doc.template.name.replace('.docx', '')}_bulk.zip"
        else:
            filename = f"{merged_doc.template.name.replace('.docx', '')}_merged.docx"
        
        response = FileResponse(
            open(file_path, 'rb'),
            as_attachment=True,
            filename=filename
        )
        return response
    except FileNotFoundError:
        messages.error(request, "File not found on server")
        return redirect('merge_history')


@login_required
def delete_merged_document(request, doc_id):
    """Delete a merged document"""
    if request.method == 'POST':
        merged_doc = get_object_or_404(
            MergedDocument,
            id=doc_id,
            template__user=request.user
        )
        
        template_name = merged_doc.template.name
        template_id = merged_doc.template.id  # ✅ Save template ID before deleting
        merged_doc.delete()
        
        messages.success(request, f"Deleted merged document from '{template_name}'")
        
        # ✅ Redirect to filtered history
        return redirect(f"{reverse('merge_history')}?template={template_id}")
    
    return redirect('merge_history')






@login_required
def fill_single_document(request, template_id):
    """Fill fields for single document merge - Form style"""
    template = get_object_or_404(TemplateFile, id=template_id, user=request.user)
    
    if request.method == "POST":
        field_values = {}
        placeholders = extract_placeholders(template.file.path)
        
        for placeholder in placeholders:
            field_values[placeholder] = request.POST.get(placeholder, "")
        
        merged_doc_id = generate_single_document(template, field_values)
        messages.success(request, "Document generated successfully!")
        return redirect(f"{reverse('merge_history')}?template={template.id}")
    
    # GET request - prepare field data with presets
    placeholders = extract_placeholders(template.file.path)
    fields_with_presets = {field.name: field 
    for field in template.fields.prefetch_related('presets').all()
    }
    
    # Build a cleaner data structure
    fields_data = []
    for placeholder in placeholders:
        display_name = placeholder.replace("_", " ").title()
        
        # Find matching template field
        matching_field = fields_with_presets.get(placeholder)
       
        
        # Get preset values
        preset_values = []
        if matching_field and matching_field.presets.exists():
            preset_values = list(matching_field.presets.values_list('value', flat=True))
        
        fields_data.append({
            'raw_name': placeholder,
            'display_name': display_name,
            'presets': preset_values
        })
    
    return render(request, "fill_single_form.html", {
        "template": template,
        "fields_data": fields_data
    })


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



from django.db import IntegrityError

@login_required
def manage_field_presets(request, template_id):
    """Manage predefined values for template fields"""
    
    template = get_object_or_404(
        TemplateFile,
        id=template_id,
        user=request.user
    )

    if request.method == 'POST':
        field_id = request.POST.get('field_id')
        preset_value = request.POST.get('preset_value')

        if field_id and preset_value:
            # Clean input (important)
            preset_value = preset_value.strip()

            field = get_object_or_404(
                TemplateField,
                id=field_id,
                template=template
            )

            # ✅ Duplicate check here
            if FieldPreset.objects.filter(
                template_field=field,
                value=preset_value
            ).exists():

                messages.error(
                    request,
                    f'"{preset_value}" already exists for {field.name}'
                )
            else:
                try:
                    FieldPreset.objects.create(
                        template_field=field,
                        value=preset_value
                    )
                    messages.success(
                        request,
                        f'Added preset value for {field.name}'
                    )
                except IntegrityError:
                    messages.error(
                        request,
                        "Duplicate preset detected."
                    )

        return redirect('manage_field_presets', template_id=template.id)

    fields_with_presets = template.fields.prefetch_related('presets').all()

    return render(request, 'manage_presets.html', {
        'template': template,
        'fields': fields_with_presets
    })


@login_required
def delete_preset(request, preset_id):
    """Delete a preset value"""
    if request.method == 'POST':
        preset = get_object_or_404(FieldPreset, id=preset_id, template_field__template__user=request.user)
        field_id = preset.template_field.id
        field_name = preset.template_field.name
        preset.delete()
        
        # Check if it's an AJAX request
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': True})
        else:
            messages.success(request, f"Deleted preset from {field_name}")
            return redirect('edit_field_presets', field_id=field_id)
    
    return redirect('existing_template')




@login_required
def update_preset(request, preset_id):
    """Update a preset value via AJAX"""
    if request.method == 'POST':
        preset = get_object_or_404(FieldPreset, id=preset_id, template_field__template__user=request.user)
        new_value = request.POST.get('preset_value')
        
        if new_value:
            preset.value = new_value
            preset.save()
            return JsonResponse({'success': True})
        
        return JsonResponse({'success': False, 'error': 'No value provided'})
    
    return JsonResponse({'success': False, 'error': 'Invalid request'})

@login_required
def edit_field_presets(request, field_id):
    """Edit presets for a specific field"""
    field = get_object_or_404(TemplateField, id=field_id, template__user=request.user)
    presets = field.presets.all().order_by('value')
    
    return render(request, 'edit_field_presets.html', {
        'field': field,
        'presets': presets
    })