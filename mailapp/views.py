from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, FileResponse
from .forms import RegisterForm, TemplateUploadForm
from .models import TemplateFile, TemplateField, MergedDocument, MergedField
from .utils import extract_placeholders, merge_docx
from django.contrib import messages
from django.utils import timezone
from django.urls import reverse
from django.core.files.storage import default_storage
import datetime
import tempfile
import os
import zipfile
import json
from django.core.files.base import ContentFile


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


def login_view(request):
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect("dashboard")
    else:
        form = AuthenticationForm()
    return render(request, "login.html", {"form": form})


@login_required
def dashboard(request):
    return render(request, "dashboard.html")


def logout_view(request):
    logout(request)
    return redirect("login")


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


def delete_template(request, pk):
    template = get_object_or_404(TemplateFile, pk=pk, user=request.user)
    template.delete()
    messages.success(request, "Template deleted successfully")
    return redirect('existing_template')


@login_required
def merge_history(request):
    """View all merged documents for the current user"""
    merged_docs = MergedDocument.objects.filter(
        template__user=request.user
    ).select_related('template').prefetch_related('fields')
    
    template = None
    template_id = request.GET.get('template')
    if template_id:
        template = get_object_or_404(TemplateFile, id=template_id, user=request.user)
        merged_docs = merged_docs.filter(template=template)
    
    # Calculate total files count
    total_files = sum(doc.row_count for doc in merged_docs)
    
    return render(request, 'merge_history.html', {
        'merged_docs': merged_docs,
        'template': template,
        'total_files': total_files,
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
def download_individual_file(request, doc_id, file_index):
    """Download a single file from ZIP"""
    import zipfile
    
    merged_doc = get_object_or_404(
        MergedDocument,
        id=doc_id,
        template__user=request.user
    )
    
    if not merged_doc.file or not merged_doc.file.name.endswith('.zip'):
        messages.error(request, "This is not a ZIP file")
        return redirect('merge_history')
    
    try:
        with zipfile.ZipFile(merged_doc.file.path, 'r') as zip_file:
            file_info = zip_file.filelist[file_index]
            
            # Extract to temporary file
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.docx')
            temp_file.write(zip_file.read(file_info.filename))
            temp_file.close()
            
            # Return file
            response = FileResponse(
                open(temp_file.name, 'rb'),
                as_attachment=True,
                filename=file_info.filename
            )
            return response
    except Exception as e:
        messages.error(request, f"Error extracting file: {str(e)}")
        return redirect('merge_history_detail', doc_id=doc_id)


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
def view_individual_file(request, doc_id, file_index):
    """View field details of a single file from ZIP"""
    import zipfile
    
    merged_doc = get_object_or_404(
        MergedDocument,
        id=doc_id,
        template__user=request.user
    )
    
    if not merged_doc.file or not merged_doc.file.name.endswith('.zip'):
        messages.error(request, "This is not a ZIP file")
        return redirect('merge_history')
    
    try:
        with zipfile.ZipFile(merged_doc.file.path, 'r') as zip_file:
            file_info = zip_file.filelist[file_index]
            
        # Get fields for this specific row (Row numbers start from 1)
        row_number = file_index + 1
        fields = merged_doc.fields.filter(name__icontains=f"(Row {row_number})")
        
        # Debug: Check what we're getting
        print(f"Looking for Row {row_number}")
        print(f"Found {fields.count()} fields")
        for field in merged_doc.fields.all():
            print(f"Field: {field.name}")
        
        return render(request, 'individual_file_view.html', {
            'doc': merged_doc,
            'file_name': file_info.filename,
            'file_index': file_index,
            'row_number': row_number,
            'fields': fields
        })
    except Exception as e:
        messages.error(request, f"Error reading file: {str(e)}")
        return redirect('merge_history_detail', doc_id=doc_id)
    

@login_required
def delete_individual_file(request, doc_id, file_index):
    """Delete a single file from ZIP archive"""
    import zipfile
    
    if request.method != 'POST':
        return redirect('merge_history_detail', doc_id=doc_id)
    
    merged_doc = get_object_or_404(
        MergedDocument,
        id=doc_id,
        template__user=request.user
    )
    
    if not merged_doc.file or not merged_doc.file.name.endswith('.zip'):
        messages.error(request, "This is not a ZIP file")
        return redirect('merge_history')
    
    try:
        # Create a new ZIP without the deleted file
        temp_zip = tempfile.NamedTemporaryFile(delete=False, suffix='.zip')
        temp_zip.close()
        
        deleted_file_name = None
        remaining_files = 0
        
        with zipfile.ZipFile(merged_doc.file.path, 'r') as old_zip:
            with zipfile.ZipFile(temp_zip.name, 'w', zipfile.ZIP_DEFLATED) as new_zip:
                for idx, item in enumerate(old_zip.filelist):
                    if idx == file_index:
                        deleted_file_name = item.filename
                        continue  # Skip this file
                    new_zip.writestr(item, old_zip.read(item.filename))
                    remaining_files += 1
        
        # Check if there are files remaining
        if remaining_files == 0:
            # If no files left, delete the entire merged document
            os.remove(temp_zip.name)
            merged_doc.delete()
            messages.success(request, "All files deleted. ZIP archive removed.")
            return redirect('merge_history')
        
        # Replace old ZIP with new ZIP
        with open(temp_zip.name, 'rb') as f:
            merged_doc.file.save(
                merged_doc.file.name.split('/')[-1],
                ContentFile(f.read())
            )
        
        # Update row count
        merged_doc.row_count = remaining_files
        merged_doc.save()
        
        # Delete associated fields for this row
        merged_doc.fields.filter(name__contains=f"(Row {file_index + 1})").delete()
        
        # Clean up temp file
        os.remove(temp_zip.name)
        
        messages.success(request, f"Deleted '{deleted_file_name}' from archive")
        return redirect('merge_history_detail', doc_id=doc_id)
        
    except Exception as e:
        messages.error(request, f"Error deleting file: {str(e)}")
        return redirect('merge_history_detail', doc_id=doc_id)




