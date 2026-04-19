from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, FileResponse
from .forms import RegisterForm
from template.models import TemplateFile, TemplateField, MergedDocument, MergedField
from .models import FieldPreset, UserProfile
from .utils import extract_placeholders, merge_docx, get_next_output_filename, generate_single_document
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

# ===========================================================================
# ADMIN REQUIRED DECORATOR
# ===========================================================================

from functools import wraps
from django.core.exceptions import PermissionDenied

def admin_required(view_func):
    """Decorator — only staff/admin users can access this view."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login
            return redirect_to_login(request.get_full_path())
        if not request.user.is_staff:
            raise PermissionDenied
        return view_func(request, *args, **kwargs)
    return wrapper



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




from django.contrib.auth.views import LoginView as DjangoLoginView
from django.contrib.auth.forms import AuthenticationForm

class RoleLoginView(DjangoLoginView):
    """
    Uses Django's built-in LoginView (all security features intact).
    Adds one check in form_valid: if the submitted role does not match
    the user's is_staff flag, re-render the form with an error instead
    of logging them in.
    """
    template_name = 'registration/login.html'

    def form_valid(self, form):
        user = form.get_user()
        role = self.request.POST.get('role', 'user')

        if role == 'admin' and not user.is_staff:
            form.add_error(None, "You don't have admin access. Please use the User login.")
            return self.form_invalid(form)

        if role == 'user' and user.is_staff:
            form.add_error(None, "Admin accounts must use the Admin login.")
            return self.form_invalid(form)

        # Role matches — let Django's LoginView handle the rest
        # (session fixation protection, login signal, redirect)
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Pass selected_role back so the toggle stays on the right side
        ctx['selected_role'] = self.request.POST.get('role', 'user')
        return ctx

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









@login_required
def delete_template(request, pk):
    template = get_object_or_404(TemplateFile, pk=pk, user=request.user)
    template.delete()
    messages.success(request, "Template deleted successfully")
    return redirect('existing_template')


@login_required
def merge_history(request):
    """View all merged documents for the current user with filtering"""

    search_field = request.GET.get('search_field', '').strip()
    search_value = request.GET.get('search_value', '').strip()

    template = None
    template_id = request.GET.get('template')
    if template_id:
        if request.user.is_staff:
            template = get_object_or_404(TemplateFile, id=template_id, user=request.user)
        else:
            template = get_object_or_404(TemplateFile, id=template_id)

    # Get available fields for the filter dropdown
    if template:
        available_fields = TemplateField.objects.filter(
            template=template
        ).values_list('name', flat=True)
    elif request.user.is_staff:
        available_fields = TemplateField.objects.filter(
            template__user=request.user
        ).values_list('name', flat=True).distinct()
    else:
        # Regular user: fields from templates they were assigned
        assigned_ids = TemplateAssignment.objects.filter(
            user=request.user
        ).values_list('template_id', flat=True)
        available_fields = TemplateField.objects.filter(
            template_id__in=assigned_ids
        ).values_list('name', flat=True).distinct()

    available_fields = sorted(list(available_fields))

    # Build base queryset — scoped by role
    if request.user.is_staff:
        # Admin sees all merges on their own templates
        merged_docs = MergedDocument.objects.filter(
            template__user=request.user
        ).select_related('template', 'created_by', 'group').prefetch_related('fields')
    else:
        # Regular user sees only merges they created
        merged_docs = MergedDocument.objects.filter(
            created_by=request.user
        ).select_related('template', 'created_by', 'group').prefetch_related('fields')

    if template:
        merged_docs = merged_docs.filter(template=template)

    # File name search
    file_search = request.GET.get('file_search', '').strip()

    # Apply field value filter
    # If search_value is set: filter by value across all fields (or one field if selected)
    if search_value:
        field_filter = {
            'merged_doc__template__user': request.user,
            'value__icontains': search_value,
        }
        if search_field:
            field_filter['name__icontains'] = search_field

        matching_doc_ids = list(
            MergedField.objects.filter(**field_filter)
            .values_list('merged_doc_id', flat=True)
            .distinct()
        )
        merged_docs = merged_docs.filter(id__in=matching_doc_ids)

    # Apply file name filter — DB-level search on the stored path (always contains the filename)
    if file_search:
        merged_docs = merged_docs.filter(file__icontains=file_search)

    # Re-evaluate queryset fresh (avoid stale prefetch cache affecting count)
    merged_docs = list(merged_docs)
    total_files = sum(doc.row_count for doc in merged_docs)

    is_filtered = bool(search_field or search_value or template_id or file_search)

    import json as _json
    from template.models import TemplateGroup, TemplateGroupMember
    # Attach field_values_json and group/next_template info to each doc
    for doc in merged_docs:
        doc.field_values_json = _json.dumps([
            {'name': f.name, 'value': f.value}
            for f in doc.fields.all()
        ])
        # Find group this template belongs to (via TemplateGroupMember)
        membership = TemplateGroupMember.objects.filter(
            template=doc.template
        ).select_related('group').first()
        if membership:
            doc.template_group    = membership.group
            doc.template_group_id = membership.group.id
            doc.template_group_name = membership.group.name
            # Check if there is a next template in the group
            next_t = membership.group.next_template(doc.template)
            doc.has_next_template = next_t is not None
            # For regular users: check if they have access to the next template
            if next_t and not request.user.is_staff:
                doc.next_template_blocked = not (
                    next_t.assigned_to_all
                    or TemplateAssignment.objects.filter(
                        template=next_t,
                        user=request.user
                    ).exists()
                )
            else:
                doc.next_template_blocked = False
            # Check if this doc already has a next-template doc generated from it
            doc.has_generated_next = doc.next_docs.exists()
        else:
            doc.template_group      = None
            doc.template_group_id   = ''
            doc.template_group_name = ''
            doc.has_next_template   = False
            doc.next_template_blocked = False
            doc.has_generated_next  = False

    # Show Group History button only when viewing a specific template that's in a group
    template_in_group = False
    if template:
        template_in_group = TemplateGroupMember.objects.filter(template=template).exists()

    return render(request, 'merge_history.html', {
        'merged_docs': merged_docs,
        'template': template,
        'total_files': total_files,
        'available_fields': available_fields,
        'search_field': search_field,
        'search_value': search_value,
        'file_search': file_search,
        'is_filtered': is_filtered,
        'template_in_group': template_in_group,
    })

@login_required
def merge_history_detail(request, doc_id):
    """View details of a specific merged document or ZIP contents"""
    import zipfile

    if request.user.is_staff:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, template__user=request.user)
    else:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, created_by=request.user)
    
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
def update_merged_field(request, doc_id):
    """
    AJAX endpoint — update one or more field values for a merged document.
    Re-generates the saved .docx file so the stored file reflects the new values.
    Returns JSON: {success, updated_fields: [{name, value}], error}
    """
    from django.core.files.base import ContentFile
    from mailapp.utils import merge_docx

    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Method not allowed'}, status=405)

    # Scope check — admin sees own-template docs; user sees own docs
    if request.user.is_staff:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, template__user=request.user)
    else:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, created_by=request.user)

    try:
        payload = json.loads(request.body)
        edits = payload.get('fields', {})  # {field_name: new_value, ...}
    except (json.JSONDecodeError, AttributeError):
        return JsonResponse({'success': False, 'error': 'Invalid JSON payload'}, status=400)

    if not edits:
        return JsonResponse({'success': False, 'error': 'No fields provided'}, status=400)

    # 1. Update DB field values
    updated = []
    for name, new_value in edits.items():
        try:
            mf = merged_doc.fields.get(name=name)
            mf.value = new_value
            mf.save(update_fields=['value'])
            updated.append({'name': name, 'value': new_value})
        except MergedField.DoesNotExist:
            pass  # silently skip fields that don't exist

    # 2. Re-generate the .docx file with all current field values
    try:
        all_field_values = {f.name: f.value for f in merged_doc.fields.all()}
        template_path = merged_doc.template.file.path

        output_path = tempfile.mktemp(prefix='merged_edit_', suffix='.docx')
        merge_docx(template_path, all_field_values, output_path)

        # Keep the same filename, just overwrite content
        existing_filename = os.path.basename(merged_doc.file.name)
        with open(output_path, 'rb') as f:
            merged_doc.file.save(existing_filename, ContentFile(f.read()), save=True)

        # Update summary
        preview_vals = list(all_field_values.values())[:3]
        merged_doc.summary = ' | '.join(preview_vals)
        merged_doc.save(update_fields=['summary', 'file'])

        os.remove(output_path)
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'File regeneration failed: {str(e)}'}, status=500)

    return JsonResponse({'success': True, 'updated_fields': updated})



@login_required
def download_merged_document(request, doc_id):
    """Download a previously generated document as docx or pdf."""
    import subprocess

    if request.user.is_staff:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, template__user=request.user)
    else:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, created_by=request.user)

    if not merged_doc.file:
        messages.error(request, "File not found")
        return redirect('merge_history')

    file_path = merged_doc.file.path
    fmt = request.GET.get('format', 'docx').lower()

    # ZIP files can only be downloaded as-is
    if file_path.endswith('.zip'):
        fmt = 'zip'

    try:
        if fmt == 'pdf' and not file_path.endswith('.zip'):
            # Convert docx → PDF using LibreOffice headless
            with tempfile.TemporaryDirectory() as tmp_dir:
                result = subprocess.run(
                    ['libreoffice', '--headless', '--convert-to', 'pdf',
                     '--outdir', tmp_dir, file_path],
                    capture_output=True, timeout=30
                )
                if result.returncode != 0:
                    messages.error(request, "PDF conversion failed. Please try downloading as DOCX.")
                    return redirect('merge_history')

                base_name = os.path.splitext(os.path.basename(file_path))[0]
                pdf_path = os.path.join(tmp_dir, f"{base_name}.pdf")

                if not os.path.exists(pdf_path):
                    messages.error(request, "PDF conversion failed. Please try downloading as DOCX.")
                    return redirect('merge_history')

                pdf_data = open(pdf_path, 'rb').read()

            filename = os.path.splitext(os.path.basename(merged_doc.file.name))[0] + '.pdf'
            response = HttpResponse(pdf_data, content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response

        else:
            # Original docx / zip download
            if file_path.endswith('.zip'):
                filename = f"{merged_doc.template.name.replace('.docx', '')}_bulk.zip"
            else:
                filename = os.path.basename(merged_doc.file.name)

            response = FileResponse(
                open(file_path, 'rb'),
                as_attachment=True,
                filename=filename
            )
            return response

    except subprocess.TimeoutExpired:
        messages.error(request, "PDF conversion timed out. Please try downloading as DOCX.")
        return redirect('merge_history')
    except FileNotFoundError:
        messages.error(request, "File not found on server")
        return redirect('merge_history')


@login_required
def delete_merged_document(request, doc_id):
    """Delete a merged document"""
    if request.method == 'POST':
        if request.user.is_staff:
            merged_doc = get_object_or_404(MergedDocument, id=doc_id, template__user=request.user)
        else:
            merged_doc = get_object_or_404(MergedDocument, id=doc_id, created_by=request.user)
        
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
    if request.user.is_staff:
        template = get_object_or_404(TemplateFile, id=template_id, user=request.user)
    else:
        assigned_ids = list(TemplateAssignment.objects.filter(
            user=request.user
        ).values_list('template_id', flat=True))
        template = get_object_or_404(TemplateFile, id=template_id)
        if not template.assigned_to_all and int(template_id) not in assigned_ids:
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied

    if request.method == "POST":
        field_values = {}
        placeholders = extract_placeholders(template.file.path)
        
        for placeholder in placeholders:
            field_values[placeholder] = request.POST.get(placeholder, "")
        
        merged_doc_id = generate_single_document(template, field_values, request.user)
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


# generate_single_document is now in mailapp/utils.py



from django.db import IntegrityError

@admin_required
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


@admin_required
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




@admin_required
def update_preset(request, preset_id):
    """Update a preset value via AJAX"""
    if request.method == 'POST':
        preset = get_object_or_404(FieldPreset, id=preset_id, template_field__template__user=request.user)
        # JS sends `value=...` (not `preset_value=...`)
        new_value = request.POST.get('value') or request.POST.get('preset_value')
        new_value = new_value.strip() if new_value else None
        
        if new_value:
            preset.value = new_value
            preset.save()
            return JsonResponse({'success': True})
        
        return JsonResponse({'success': False, 'error': 'No value provided'})
    
    return JsonResponse({'success': False, 'error': 'Invalid request'})

@admin_required
def edit_field_presets(request, field_id):
    """Edit presets for a specific field"""
    field = get_object_or_404(TemplateField, id=field_id, template__user=request.user)
    presets = field.presets.all().order_by('value')
    
    return render(request, 'edit_field_presets.html', {
        'field': field,
        'presets': presets
    })

@login_required
def preview_merged_document(request, doc_id):
    """
    Convert a merged .docx to PDF on-the-fly using LibreOffice headless
    and return it as styled HTML so the browser renders it like a Word document
    inside an <iframe>. Only works for single .docx files (not ZIPs).
    """
    import subprocess

    if request.user.is_staff:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, template__user=request.user)
    else:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, created_by=request.user)

    if not merged_doc.file:
        return HttpResponse("File not found", status=404)

    file_path = merged_doc.file.path

    if not os.path.exists(file_path):
        return HttpResponse("File not found on server", status=404)

    if file_path.endswith('.zip'):
        return HttpResponse("Preview not available for ZIP files", status=400)

    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            result = subprocess.run(
                [
                    'libreoffice', '--headless',
                    '--convert-to', 'html',
                    '--outdir', tmp_dir,
                    file_path
                ],
                capture_output=True,
                timeout=30
            )

            if result.returncode != 0:
                return HttpResponse(
                    f"Preview conversion failed: {result.stderr.decode()}",
                    status=500
                )

            base_name = os.path.splitext(os.path.basename(file_path))[0]
            html_path = os.path.join(tmp_dir, f"{base_name}.html")

            if not os.path.exists(html_path):
                return HttpResponse("HTML conversion failed", status=500)

            with open(html_path, 'r', encoding='utf-8', errors='replace') as f:
                raw_html = f.read()

        # Inject a wrapper style so it looks like a Word page inside the iframe
        page_style = """
        <style>
            body {
                font-family: 'Calibri', 'Liberation Serif', serif;
                background: #e8e8e8;
                margin: 0;
                padding: 30px 20px;
            }
            .docx-page {
                background: white;
                max-width: 850px;
                margin: 0 auto;
                padding: 96px 96px;
                box-shadow: 0 4px 24px rgba(0,0,0,0.18);
                min-height: 1100px;
                box-sizing: border-box;
            }
            table {
                border-collapse: collapse;
                width: 100%;
            }
            td, th {
                padding: 4px 8px;
            }
            p { margin: 0 0 6px 0; }
        </style>
        """

        # Insert style into <head> and wrap body content in .docx-page div
        styled_html = raw_html.replace(
            '</head>',
            page_style + '</head>'
        )
        styled_html = styled_html.replace(
            '<body', '<body'
        )
        # Wrap the body content in a page div
        styled_html = styled_html.replace(
            '</head>', '</head>'
        )
        # Find body tag and wrap its contents
        import re as _re
        styled_html = _re.sub(
            r'(<body[^>]*>)',
            r'\1<div class="docx-page">',
            styled_html
        )
        styled_html = styled_html.replace('</body>', '</div></body>')

        response = HttpResponse(styled_html, content_type='text/html; charset=utf-8')
        response['X-Frame-Options'] = 'SAMEORIGIN'
        return response

    except subprocess.TimeoutExpired:
        return HttpResponse("Preview timed out", status=500)
    except Exception as e:
        return HttpResponse(f"Preview error: {str(e)}", status=500)


@login_required
def preview_template(request, template_id):
    """
    Convert a template .docx to styled HTML using LibreOffice headless
    and return it so the browser can render it inside an <iframe>.
    Same approach as preview_merged_document but for the source template file.
    """
    import subprocess

    # Permission check — staff sees their own templates, users see assigned ones
    if request.user.is_staff:
        template = get_object_or_404(TemplateFile, id=template_id, user=request.user)
    else:
        from template.models import TemplateAssignment
        assigned_ids = list(TemplateAssignment.objects.filter(
            user=request.user
        ).values_list('template_id', flat=True))
        template = get_object_or_404(TemplateFile, id=template_id)
        if not template.assigned_to_all and template_id not in assigned_ids:
            return HttpResponse("Access denied", status=403)

    if not template.file:
        return HttpResponse("Template file not found", status=404)

    file_path = template.file.path

    if not os.path.exists(file_path):
        return HttpResponse("Template file not found on server", status=404)

    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            result = subprocess.run(
                [
                    'libreoffice', '--headless',
                    '--convert-to', 'html',
                    '--outdir', tmp_dir,
                    file_path
                ],
                capture_output=True,
                timeout=30
            )

            if result.returncode != 0:
                return HttpResponse(
                    "<p style='padding:20px;color:#c05a4a;font-family:sans-serif;'>"
                    "Preview unavailable — LibreOffice conversion failed.</p>",
                    status=200
                )

            base_name = os.path.splitext(os.path.basename(file_path))[0]
            html_path = os.path.join(tmp_dir, f"{base_name}.html")

            if not os.path.exists(html_path):
                return HttpResponse(
                    "<p style='padding:20px;color:#c05a4a;font-family:sans-serif;'>"
                    "Preview unavailable — HTML file not generated.</p>",
                    status=200
                )

            with open(html_path, 'r', encoding='utf-8', errors='replace') as f:
                raw_html = f.read()

        # Inject page styling identical to merged document preview
        page_style = """
        <style>
            body {
                font-family: 'Calibri', 'Liberation Serif', serif;
                background: #f0ede8;
                margin: 0;
                padding: 24px 16px;
            }
            .docx-page {
                background: white;
                max-width: 820px;
                margin: 0 auto;
                padding: 72px 80px;
                box-shadow: 0 2px 20px rgba(0,0,0,0.12);
                min-height: 400px;
                box-sizing: border-box;
            }
            table { border-collapse: collapse; width: 100%; }
            td, th { padding: 4px 8px; }
            p { margin: 0 0 6px 0; }
        </style>
        """

        import re as _re
        styled_html = raw_html.replace('</head>', page_style + '</head>')
        styled_html = _re.sub(r'(<body[^>]*>)', r'\1<div class="docx-page">', styled_html)
        styled_html = styled_html.replace('</body>', '</div></body>')

        response = HttpResponse(styled_html, content_type='text/html; charset=utf-8')
        response['X-Frame-Options'] = 'SAMEORIGIN'
        return response

    except subprocess.TimeoutExpired:
        return HttpResponse(
            "<p style='padding:20px;color:#c05a4a;font-family:sans-serif;'>"
            "Preview timed out. The template may be too large.</p>",
            status=200
        )
    except Exception as e:
        return HttpResponse(
            f"<p style='padding:20px;color:#c05a4a;font-family:sans-serif;'>"
            f"Preview error: {str(e)}</p>",
            status=200
        )



# ===========================================================================
# MANAGE USERS — admin creates / deletes users
# ===========================================================================

from django.contrib.auth.models import User as AuthUser
from template.models import TemplateAssignment, TemplateFile as TFile


@admin_required
def manage_users(request):
    """Admin page: create users and assign templates to them."""
    if request.method == 'POST':
        action = request.POST.get('action')

        # ── Create new user ──────────────────────────────────────────────
        if action == 'create_user':
            username = request.POST.get('username', '').strip()
            password = request.POST.get('password', '').strip()

            if not username or not password:
                messages.error(request, 'Username and password are required.')
            elif AuthUser.objects.filter(username=username).exists():
                messages.error(request, f'Username "{username}" already exists.')
            else:
                new_user = AuthUser.objects.create_user(
                    username=username,
                    password=password,
                    is_staff=False
                )
                # Link new user to the admin who created them
                UserProfile.objects.create(
                    user=new_user,
                    created_by=request.user
                )
                messages.success(request, f'User "{username}" created successfully.')
            return redirect('manage_users')

        # ── Delete user ──────────────────────────────────────────────────
        if action == 'delete_user':
            user_id = request.POST.get('user_id')
            user = get_object_or_404(
                AuthUser, id=user_id, is_staff=False,
                profile__created_by=request.user
            )
            username = user.username
            user.delete()
            messages.success(request, f'User "{username}" deleted.')
            return redirect('manage_users')

        # ── Assign template to user ──────────────────────────────────────
        if action == 'assign_template':
            user_id     = request.POST.get('user_id')
            template_id = request.POST.get('template_id')
            user     = get_object_or_404(AuthUser, id=user_id, is_staff=False)
            template = get_object_or_404(TFile, id=template_id, user=request.user)
            obj, created = TemplateAssignment.objects.get_or_create(
                template=template, user=user
            )
            if created:
                messages.success(request, f'"{template.name}" assigned to "{user.username}".')
            else:
                messages.warning(request, f'Already assigned.')
            return redirect('manage_users')

        # ── Remove template assignment ───────────────────────────────────
        if action == 'remove_assignment':
            assignment_id = request.POST.get('assignment_id')
            assignment = get_object_or_404(
                TemplateAssignment,
                id=assignment_id,
                template__user=request.user
            )
            assignment.delete()
            messages.success(request, 'Assignment removed.')
            return redirect('manage_users')

        # ── Revoke template from user ────────────────────────────────────
        if action == 'revoke_template':
            assignment_id = request.POST.get('assignment_id')
            assignment = get_object_or_404(
                TemplateAssignment,
                id=assignment_id,
                template__user=request.user
            )
            uname = assignment.user.username
            tname = assignment.template.name
            assignment.delete()
            messages.success(request, f'Revoked "{tname}" from "{uname}".')
            return redirect('manage_users')

        # ── Toggle assign_to_all on a template ───────────────────────────
        if action == 'toggle_assign_all':
            template_id = request.POST.get('template_id')
            tmpl = get_object_or_404(TFile, id=template_id, user=request.user)
            tmpl.assigned_to_all = not tmpl.assigned_to_all
            tmpl.save()
            state = 'visible to all users' if tmpl.assigned_to_all else 'restricted'
            messages.success(request, f'"{tmpl.name}" is now {state}.')
            return redirect('manage_users')

    # GET — build context
    users        = AuthUser.objects.filter(
        is_staff=False,
        profile__created_by=request.user
    ).order_by('username')
    my_templates = list(TFile.objects.filter(user=request.user).order_by('name'))
    assignments  = TemplateAssignment.objects.filter(
        template__user=request.user
    ).select_related('template', 'user').order_by('user__username', 'template__name')

    # Pre-compute: template_id → list of assignment info dicts
    from collections import defaultdict
    template_assigned_map = defaultdict(list)
    for a in assignments:
        template_assigned_map[a.template_id].append({
            'username': a.user.username,
            'user_id': a.user_id,
            'assignment_id': a.id,
        })

    # Attach assigned user info directly onto each template object
    for t in my_templates:
        t.assigned_user_list = template_assigned_map.get(t.id, [])

    return render(request, 'manage_users.html', {
        'users':        users,
        'my_templates': my_templates,
        'assignments':  assignments,
    })


# ===========================================================================

# ---------------------------------------------------------------------------
# PUBLIC admin registration — no login required (for first-time setup or
# when adding a new admin without logging in)
# ---------------------------------------------------------------------------
def public_admin_create(request):
    """Public page to create a new admin account — accessible from login page."""
    error = None
    success = None

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email    = request.POST.get('email', '').strip()
        password = request.POST.get('password', '').strip()
        confirm  = request.POST.get('confirm_password', '').strip()

        if not username or not password or not email:
            error = 'Username, email and password are all required.'
        elif password != confirm:
            error = 'Passwords do not match.'
        elif len(password) < 6:
            error = 'Password must be at least 6 characters.'
        elif AuthUser.objects.filter(username=username).exists():
            error = f'Username "{username}" is already taken.'
        elif AuthUser.objects.filter(email=email, is_staff=True).exists():
            error = f'An admin with email "{email}" already exists.'
        else:
            AuthUser.objects.create_user(
                username=username,
                email=email,
                password=password,
                is_staff=True,
                is_superuser=True,
            )
            success = f'Admin account "{username}" created. You can now log in.'

    return render(request, 'registration/public_admin_create.html', {
        'error': error,
        'success': success,
    })


# ---------------------------------------------------------------------------
# FORGOT PASSWORD — sends OTP code to registered admin email
# ---------------------------------------------------------------------------
import random
import time

# In-memory OTP store: {username: {'code': '123456', 'expires': timestamp}}
# Fine for LAN use — resets on server restart
_otp_store = {}

def _send_otp_email(to_email: str, code: str):
    """Send OTP via the first active EmailAccount configured in the app."""
    account = EmailAccount.objects.filter(is_active=True).first()
    if not account:
        raise Exception('No active email account configured. Please set one up in Accounts.')

    import smtplib as _smtp
    from email.mime.multipart import MIMEMultipart as _MM
    from email.mime.text import MIMEText as _MT

    msg = _MM()
    msg['Subject'] = 'Docu-Weave Password Reset Code'
    msg['From']    = account.display_email
    msg['To']      = to_email
    body = f"""Your Docu-Weave password reset code is:

    {code}

This code expires in 10 minutes. Do not share it with anyone.
If you did not request this, please ignore this email."""
    msg.attach(_MT(body, 'plain'))

    with _smtp.SMTP(account.smtp_host, account.smtp_port, timeout=30) as srv:
        if account.use_tls:
            srv.starttls()
        srv.login(account.username, account.password)
        srv.sendmail(account.username, [to_email], msg.as_bytes())


def forgot_password(request):
    """Step 1 — enter username, receive OTP on registered email."""
    error = None
    success = None

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        try:
            admin_user = AuthUser.objects.get(username=username, is_staff=True)
        except AuthUser.DoesNotExist:
            error = 'No admin account found with that username.'
        else:
            if not admin_user.email:
                error = 'No email address registered for this account. Contact another admin.'
            else:
                code = str(random.randint(100000, 999999))
                _otp_store[username] = {
                    'code': code,
                    'expires': time.time() + 600,  # 10 minutes
                    'email': admin_user.email,
                }
                try:
                    _send_otp_email(admin_user.email, code)
                    # Mask email for display: n*****@domain.com
                    parts = admin_user.email.split('@')
                    masked = parts[0][0] + '*' * (len(parts[0]) - 1) + '@' + parts[1]
                    success = f'A 6-digit code has been sent to {masked}'
                    return redirect(f'/reset-password/?username={username}&sent=1')
                except Exception as e:
                    error = f'Failed to send email: {str(e)}'

    return render(request, 'registration/forgot_password.html', {
        'error': error,
        'success': success,
    })


def reset_password_otp(request):
    """Step 2 — enter OTP code and set new password."""
    username = request.GET.get('username') or request.POST.get('username', '')
    sent = request.GET.get('sent', '')
    error = None
    success = None

    if request.method == 'POST':
        code         = request.POST.get('code', '').strip()
        new_password = request.POST.get('new_password', '').strip()
        confirm      = request.POST.get('confirm_password', '').strip()

        otp_data = _otp_store.get(username)

        if not otp_data:
            error = 'No reset request found. Please go back and request a new code.'
        elif time.time() > otp_data['expires']:
            del _otp_store[username]
            error = 'This code has expired. Please request a new one.'
        elif code != otp_data['code']:
            error = 'Incorrect code. Please try again.'
        elif not new_password:
            error = 'New password cannot be empty.'
        elif new_password != confirm:
            error = 'Passwords do not match.'
        elif len(new_password) < 6:
            error = 'Password must be at least 6 characters.'
        else:
            try:
                admin_user = AuthUser.objects.get(username=username, is_staff=True)
                admin_user.set_password(new_password)
                admin_user.save()
                del _otp_store[username]
                success = 'Password reset successfully. You can now log in.'
            except AuthUser.DoesNotExist:
                error = 'Admin account not found.'

    return render(request, 'registration/reset_password_otp.html', {
        'username': username,
        'sent': sent,
        'error': error,
        'success': success,
    })

# ===========================================================================
# ===========================================================================
# EMAIL VIEWS
# ===========================================================================

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from email.utils import formataddr

from .models import EmailLog, EmailAccount


def _send_via_account(account: EmailAccount, from_addr: str,
                       to_addr: str, subject: str, body: str, attachment_path: str):
    """
    Send through *account*'s SMTP credentials.
    The From header is set to *from_addr* (whatever the user typed),
    so the recipient sees that address — not the SMTP login address.
    Gmail requires the sender to match the authenticated account unless
    you use a 'Send mail as' alias configured in Gmail settings.
    For full any-address freedom, use a custom SMTP relay.
    """
    msg = MIMEMultipart()
    msg['Subject'] = subject
    msg['From']    = from_addr
    msg['To']      = to_addr
    msg.attach(MIMEText(body, 'plain'))

    if attachment_path and os.path.exists(attachment_path):
        filename = os.path.basename(attachment_path)
        with open(attachment_path, 'rb') as f:
            part = MIMEBase('application',
                'vnd.openxmlformats-officedocument.wordprocessingml.document')
            part.set_payload(f.read())
        encoders.encode_base64(part)
        part.add_header('Content-Disposition', f'attachment; filename="{filename}"')
        msg.attach(part)

    with smtplib.SMTP(account.smtp_host, account.smtp_port, timeout=30) as srv:
        if account.use_tls:
            srv.starttls()
        srv.login(account.username, account.password)
        srv.sendmail(account.username, [to_addr], msg.as_bytes())


@login_required
def send_document_email(request, doc_id):
    """
    Compose and send a merged document as an email attachment.
    - User picks which SMTP account to send through.
    - User types any From address — it appears as the sender to the recipient.
    - Mail sent via Gmail accounts appears in that Gmail account's Sent folder.
    """
    if request.user.is_staff:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, template__user=request.user)
    else:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, created_by=request.user)

    accounts = EmailAccount.objects.filter(is_active=True)

    if request.method == 'POST':
        account_id = request.POST.get('account_id', '').strip()
        from_email = request.POST.get('from_email', '').strip()
        to_email   = request.POST.get('to_email', '').strip()
        subject    = request.POST.get('subject', '').strip()
        body       = request.POST.get('body', '').strip()

        ctx = {
            'doc': merged_doc,
            'accounts': accounts,
            'account_id': account_id,
            'from_email': from_email,
            'to_email': to_email,
            'subject': subject,
            'body': body,
        }

        if not all([account_id, from_email, to_email, subject, body]):
            messages.error(request, 'All fields are required.')
            return render(request, 'send_email.html', ctx)

        account = get_object_or_404(EmailAccount, id=account_id, is_active=True)

        success   = True
        error_msg = ''

        try:
            _send_via_account(account, from_email, to_email, subject, body, merged_doc.file.path)
        except Exception as exc:
            success   = False
            error_msg = str(exc)

        EmailLog.objects.create(
            merged_doc=merged_doc,
            sent_by=request.user,
            account=account,
            from_email=from_email,
            to_email=to_email,
            subject=subject,
            body=body,
            success=success,
            error_message=error_msg,
        )

        # AJAX — return JSON so the frontend can show a success popup then redirect
        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        if is_ajax:
            if success:
                redirect_url = reverse('email_history') + f'?template={merged_doc.template.id}'
                return JsonResponse({'success': True, 'redirect_url': redirect_url, 'to_email': to_email})
            else:
                return JsonResponse({'success': False, 'error': error_msg})

        # Non-AJAX fallback (plain POST)
        if success:
            messages.success(request, f'Email sent to {to_email} successfully.')
            return redirect(reverse('email_history') + f'?template={merged_doc.template.id}')

        messages.error(request, f'Failed to send email: {error_msg}')
        ctx['account_id'] = str(account.id)
        return render(request, 'send_email.html', ctx)

    # GET — default From = first account's display_email
    first = accounts.first()
    return render(request, 'send_email.html', {
        'doc': merged_doc,
        'accounts': accounts,
        'account_id': str(first.id) if first else '',
        'from_email': first.display_email if first else '',
        'to_email': '',
        'subject': f'Document from {merged_doc.template.name}',
        'body': 'Please find the attached document.',
    })


@login_required
def email_history(request):
    """All sent emails, filterable by template."""
    from django.db.models import Q
    template_id = request.GET.get('template')
    selected_from_email = request.GET.get('from_email')
    selected_to_email = request.GET.get('to_email')
    selected_user = request.GET.get('user')
    sort_order = request.GET.get('sort_order', 'desc')

    if request.user.is_staff:
        logs = EmailLog.objects.filter(
            merged_doc__template__user=request.user
        ).select_related('merged_doc', 'merged_doc__template', 'sent_by', 'account')
    else:
        logs = EmailLog.objects.filter(
            sent_by=request.user
        ).select_related('merged_doc', 'merged_doc__template', 'sent_by', 'account')

    template = None
    if template_id:
        from template.models import TemplateFile as TF
        template = get_object_or_404(TF, id=template_id)
        logs = logs.filter(merged_doc__template=template)

    # Filter by From Email
    if selected_from_email:
        logs = logs.filter(from_email=selected_from_email)

    # Filter by To Email
    if selected_to_email:
        logs = logs.filter(to_email=selected_to_email)

    # Filter by User (Sent By)
    if selected_user and request.user.is_staff:
        logs = logs.filter(sent_by_id=selected_user)

    # Apply sorting
    if sort_order == 'asc':
        logs = logs.order_by('sent_at')
    else:
        logs = logs.order_by('-sent_at')

    # Get unique from emails for dropdown
    if request.user.is_staff:
        email_scope_filter = Q(merged_doc__template__user=request.user)
    else:
        email_scope_filter = Q(sent_by=request.user)

    unique_from_emails = EmailLog.objects.filter(
        email_scope_filter
    ).values_list('from_email', flat=True).distinct().order_by('from_email')

    # Get unique to emails for dropdown
    unique_to_emails = EmailLog.objects.filter(
        email_scope_filter
    ).values_list('to_email', flat=True).distinct().order_by('to_email')

    # All templates available to this user for the filter bar
    if request.user.is_staff:
        from template.models import TemplateFile as TF2
        all_templates = TF2.objects.filter(user=request.user).order_by('name')
    else:
        from template.models import TemplateAssignment, TemplateFile as TF2
        assigned_ids = TemplateAssignment.objects.filter(
            user=request.user).values_list('template_id', flat=True)
        all_templates = TF2.objects.filter(
            Q(id__in=assigned_ids) | Q(assigned_to_all=True)
        ).order_by('name')

    # Get all users for staff filter dropdown
    from django.contrib.auth.models import User
    if request.user.is_staff:
        all_users = User.objects.filter(is_staff=False).order_by('username')
    else:
        all_users = []

    # Get selected user's username for display
    selected_user_username = None
    if selected_user:
        try:
            selected_user_obj = User.objects.get(id=selected_user)
            selected_user_username = selected_user_obj.username
        except User.DoesNotExist:
            pass

    return render(request, 'email_history.html', {
        'logs': logs,
        'template': template,
        'all_templates': all_templates,
        'unique_from_emails': unique_from_emails,
        'unique_to_emails': unique_to_emails,
        'selected_from_email': selected_from_email,
        'selected_to_email': selected_to_email,
        'selected_user': selected_user,
        'selected_user_username': selected_user_username,
        'all_users': all_users,
        'sort_order': sort_order,
    })

# ===========================================================================
# EMAIL ACCOUNT MANAGEMENT  (admin-only custom page)
# ===========================================================================

@login_required

# ===========================================================================
# EMAIL ACCOUNT MANAGEMENT  (admin-only)
# ===========================================================================

@login_required
@admin_required
def manage_email_accounts(request):
    """List all SMTP sending accounts."""
    accounts = EmailAccount.objects.all()
    return render(request, 'manage_email_accounts.html', {
        'accounts': accounts,
    })


@login_required
@admin_required
def email_account_add(request):
    """Dedicated page to add a new SMTP account."""
    if request.method == 'POST':
        name          = request.POST.get('name', '').strip()
        provider      = request.POST.get('provider', 'gmail').strip()
        smtp_host     = request.POST.get('smtp_host', '').strip()
        smtp_port     = request.POST.get('smtp_port', '587').strip()
        use_tls       = request.POST.get('use_tls') == 'on'
        username      = request.POST.get('username', '').strip()
        password      = request.POST.get('password', '').strip()
        display_email = request.POST.get('display_email', '').strip()
        is_active     = request.POST.get('is_active') == 'on'

        errors = {}
        if not name:          errors['name'] = 'Required.'
        if not smtp_host:     errors['smtp_host'] = 'Required.'
        if not username:      errors['username'] = 'Required.'
        if not password:      errors['password'] = 'Required.'
        if not display_email: errors['display_email'] = 'Required.'

        try:
            port = int(smtp_port)
        except (ValueError, TypeError):
            errors['smtp_port'] = 'Must be a number.'
            port = 587

        if errors:
            return render(request, 'email_account_add.html', {
                'errors': errors,
                'form': request.POST,
                'providers': EmailAccount.PROVIDER_CHOICES,
            })

        EmailAccount.objects.create(
            name=name, provider=provider,
            smtp_host=smtp_host, smtp_port=port,
            use_tls=use_tls, username=username,
            password=password, display_email=display_email,
            is_active=is_active,
        )
        messages.success(request, f'Account "{name}" added successfully.')
        return redirect('manage_email_accounts')

    return render(request, 'email_account_add.html', {
        'providers': EmailAccount.PROVIDER_CHOICES,
        'form': {},
    })


@login_required
@admin_required
def email_account_edit(request, account_id):
    """Dedicated page to edit an existing SMTP account."""
    account = get_object_or_404(EmailAccount, id=account_id)

    if request.method == 'POST':
        name          = request.POST.get('name', '').strip()
        provider      = request.POST.get('provider', 'gmail').strip()
        smtp_host     = request.POST.get('smtp_host', '').strip()
        smtp_port     = request.POST.get('smtp_port', '587').strip()
        use_tls       = request.POST.get('use_tls') == 'on'
        username      = request.POST.get('username', '').strip()
        password      = request.POST.get('password', '').strip()
        display_email = request.POST.get('display_email', '').strip()
        is_active     = request.POST.get('is_active') == 'on'

        errors = {}
        if not name:          errors['name'] = 'Required.'
        if not smtp_host:     errors['smtp_host'] = 'Required.'
        if not username:      errors['username'] = 'Required.'
        if not display_email: errors['display_email'] = 'Required.'

        try:
            port = int(smtp_port)
        except (ValueError, TypeError):
            errors['smtp_port'] = 'Must be a number.'
            port = account.smtp_port

        if errors:
            return render(request, 'email_account_edit.html', {
                'account': account,
                'errors': errors,
                'form': request.POST,
                'providers': EmailAccount.PROVIDER_CHOICES,
            })

        account.name          = name
        account.provider      = provider
        account.smtp_host     = smtp_host
        account.smtp_port     = port
        account.use_tls       = use_tls
        account.username      = username
        account.display_email = display_email
        account.is_active     = is_active
        if password:
            account.password  = password
        account.save()
        messages.success(request, f'Account "{name}" updated successfully.')
        return redirect('manage_email_accounts')

    return render(request, 'email_account_edit.html', {
        'account': account,
        'providers': EmailAccount.PROVIDER_CHOICES,
        'form': {},
    })


@login_required
@admin_required
def email_account_delete(request, account_id):
    """Delete a sending account."""
    if request.method == 'POST':
        account = get_object_or_404(EmailAccount, id=account_id)
        name = account.name
        account.delete()
        messages.success(request, f'Account "{name}" deleted.')
    return redirect('manage_email_accounts')


@login_required
@admin_required
def email_account_toggle(request, account_id):
    """Toggle is_active — supports AJAX and plain redirect."""
    account = get_object_or_404(EmailAccount, id=account_id)
    account.is_active = not account.is_active
    account.save(update_fields=['is_active'])
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'is_active': account.is_active})
    return redirect('manage_email_accounts')


@login_required
@admin_required
def email_account_test(request, account_id):
    """Send a live test email through the account to verify SMTP settings."""
    if request.method != 'POST':
        return redirect('manage_email_accounts')

    account = get_object_or_404(EmailAccount, id=account_id)
    test_to = request.POST.get('test_to', '').strip()

    if not test_to:
        messages.error(request, 'Provide a test recipient address.')
        return redirect('manage_email_accounts')

    try:
        _send_via_account(
            account,
            from_addr=account.display_email,
            to_addr=test_to,
            subject='Docu-Weave — SMTP Test',
            body=(
                f'This is a test email from the "{account.name}" account in Docu-Weave.\n\n'
                'If you received this, the SMTP settings are working correctly.'
            ),
            attachment_path=None,
        )
        messages.success(request, f'Test email sent to {test_to} via "{account.name}" successfully.')
    except Exception as exc:
        messages.error(request, f'Test failed for "{account.name}": {exc}')

    return redirect('manage_email_accounts')