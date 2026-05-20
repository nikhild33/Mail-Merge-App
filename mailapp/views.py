from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, FileResponse
from .forms import RegisterForm
from template.models import TemplateFile, TemplateField, MergedDocument, MergedField
from .models import FieldPreset, UserProfile, EmailLog, EmailAccount, UserGroup,EmailDraft
from mailapp.utils import extract_placeholders,generate_single_document, get_user_accessible_template_ids, user_can_access_template
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from django.urls import reverse
from django.core.files.storage import default_storage
import tempfile
import os
import html
import json
from django.core.files.base import ContentFile
from django.views.decorators.cache import never_cache
from functools import wraps
from django.core.exceptions import PermissionDenied
from django.contrib.auth.views import LoginView as DjangoLoginView
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from email.utils import formataddr


# ADMIN REQUIRED DECORATOR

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


@never_cache
@login_required
def dashboard(request):
    return render(request, "dashboard.html")



@admin_required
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
        # Regular user: fields from templates they can access via their group
        assigned_ids = get_user_accessible_template_ids(request.user)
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
                doc.next_template_blocked = not user_can_access_template(request.user, next_t)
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
                import platform as _platform
                if _platform.system() == 'Windows':
                    _soffice = r'C:\Program Files\LibreOffice\program\soffice.exe'
                else:
                    import shutil as _shutil
                    _soffice = _shutil.which('soffice') or _shutil.which('libreoffice') or 'libreoffice'
                result = subprocess.run(
                [_soffice, '--headless', '--convert-to', 'pdf',
                '--outdir', tmp_dir, file_path],
                capture_output=True, timeout=60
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
def duplicate_merge(request, doc_id):
    """
    Duplicate Merge — open the fill form for an existing merged document's
    template, pre-filled with that document's field values so the user only
    needs to change what's different.

    GET  → render fill form pre-populated with existing field values
    POST → generate a brand-new MergedDocument (original is untouched)

    Access: anyone who can normally merge that template may duplicate.
    Archived templates are also supported (same rule as fill_single_document).
    """
    # ── Permission: find the source document ──────────────────────────────
    if request.user.is_staff:
        source_doc = get_object_or_404(
            MergedDocument, id=doc_id, template__user=request.user
        )
    else:
        # Regular user: must have created it OR have access to the template
        from template.models import TemplateAssignment as _TA
        from mailapp.models import UserProfile as _UP

        group_ids      = get_user_accessible_template_ids(request.user)
        individual_ids = set(
            _TA.objects.filter(user=request.user)
            .values_list('template_id', flat=True)
        )
        all_accessible_ids = group_ids | individual_ids

        from django.db.models import Q as _Q
        try:
            _admin   = _UP.objects.get(user=request.user).created_by
            _admin_q = _Q(template__user=_admin, template__assigned_to_all=True)
        except _UP.DoesNotExist:
            _admin_q = _Q(pk__in=[])

        source_doc = get_object_or_404(
            MergedDocument,
            _Q(id=doc_id) & (
                _Q(created_by=request.user) |
                _Q(template_id__in=all_accessible_ids) |
                _admin_q
            )
        )

    template = source_doc.template

    # ── Build existing field values dict ──────────────────────────────────
    existing_values = {
        mf.name: mf.value
        for mf in source_doc.fields.all()
    }

    # ── POST: generate new document ───────────────────────────────────────
    if request.method == 'POST':
        placeholders   = extract_placeholders(template.file.path)
        field_values   = {p: request.POST.get(p, '') for p in placeholders}
        generate_single_document(template, field_values, request.user)
        messages.success(
            request,
            f'New document generated from "{template.name}". '
            f'Original document #{doc_id} is unchanged.'
        )
        return redirect(f"{reverse('merge_history')}?template={template.id}")

    # ── GET: build fields_data with pre-filled values ─────────────────────
    placeholders      = extract_placeholders(template.file.path)
    fields_with_presets = {
        field.name: field
        for field in template.fields.prefetch_related('presets').all()
    }

    fields_data = []
    for placeholder in placeholders:
        display_name   = placeholder.replace('_', ' ').title()
        matching_field = fields_with_presets.get(placeholder)
        preset_values  = []
        if matching_field and matching_field.presets.exists():
            preset_values = list(matching_field.presets.values_list('value', flat=True))

        fields_data.append({
            'raw_name':    placeholder,
            'display_name': display_name,
            'presets':     preset_values,
            'prefill':     existing_values.get(placeholder, ''),
        })

    return render(request, 'duplicate_merge_form.html', {
        'template':    template,
        'source_doc':  source_doc,
        'fields_data': fields_data,
    })


@login_required
def fill_single_document(request, template_id):
    """Fill fields for single document merge - Form style.
    Archived templates are still mergeable by assigned users — they appear
    in the Archived Templates page for exactly this purpose.
    """
    if request.user.is_staff:
        template = get_object_or_404(TemplateFile, id=template_id, user=request.user)
    else:
        # Check both group-based AND individual assignments
        # (archived templates keep their assignments, so both sources are needed)
        from template.models import TemplateAssignment as _TA
        group_ids = get_user_accessible_template_ids(request.user)
        individual_ids = set(
            _TA.objects.filter(user=request.user)
            .values_list('template_id', flat=True)
        )
        all_accessible_ids = group_ids | individual_ids
        template = get_object_or_404(TemplateFile, id=template_id)
        # assigned_to_all must belong to the user's own admin
        from mailapp.models import UserProfile as _UP
        try:
            _admin = _UP.objects.get(user=request.user).created_by
            is_public = template.assigned_to_all and template.user == _admin
        except _UP.DoesNotExist:
            is_public = False
        if not is_public and int(template_id) not in all_accessible_ids:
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

            #  Duplicate check here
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


def _docx_to_html(file_path):
    """
    Convert a .docx file to an HTML string using python-docx.
    Works on Windows without LibreOffice.
    Preserves paragraphs, bold, italic, underline, tables, and font sizes.
    """
    from docx import Document
    from docx.shared import RGBColor
    import html as html_lib

    doc = Document(file_path)
    parts = []

    def run_to_html(run):
        text = html_lib.escape(run.text)
        if not text:
            return ''
        style = []
        if run.bold:
            text = f'<strong>{text}</strong>'
        if run.italic:
            text = f'<em>{text}</em>'
        if run.underline:
            text = f'<u>{text}</u>'
        if run.font.size:
            pt = run.font.size.pt
            style.append(f'font-size:{pt}pt')
        if run.font.color and run.font.color.type is not None:
            try:
                rgb = run.font.color.rgb
                style.append(f'color:#{rgb}')
            except Exception:
                pass
        if style:
            text = f'<span style="{";".join(style)}">{text}</span>'
        return text

    def para_to_html(para):
        inner = ''.join(run_to_html(r) for r in para.runs)
        if not inner.strip():
            return '<p>&nbsp;</p>'
        align = ''
        try:
            if para.alignment:
                from docx.enum.text import WD_ALIGN_PARAGRAPH
                if para.alignment == WD_ALIGN_PARAGRAPH.CENTER:
                    align = ' style="text-align:center"'
                elif para.alignment == WD_ALIGN_PARAGRAPH.RIGHT:
                    align = ' style="text-align:right"'
                elif para.alignment == WD_ALIGN_PARAGRAPH.JUSTIFY:
                    align = ' style="text-align:justify"'
        except Exception:
            pass  # Unknown alignment value — just use default left alignment
        # Heading detection
        if para.style and para.style.name.startswith('Heading'):
            try:
                level = int(para.style.name.split()[-1])
                level = min(max(level, 1), 6)
            except Exception:
                level = 2
            return f'<h{level}{align}>{inner}</h{level}>'
        return f'<p{align}>{inner}</p>'

    def table_to_html(table):
        rows_html = []
        for row in table.rows:
            cells_html = ''.join(
                f'<td style="border:1px solid #ccc;padding:6px 10px;">'
                f'{"".join(run_to_html(r) for r in cell.paragraphs[0].runs if cell.paragraphs)}'
                f'</td>'
                for cell in row.cells
            )
            rows_html.append(f'<tr>{cells_html}</tr>')
        return (
            '<table style="border-collapse:collapse;width:100%;margin:12px 0;">'
            + ''.join(rows_html)
            + '</table>'
        )

    # Iterate document body in order
    from docx.oxml.ns import qn
    body = doc.element.body
    for child in body:
        tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
        if tag == 'p':
            from docx.text.paragraph import Paragraph
            parts.append(para_to_html(Paragraph(child, doc)))
        elif tag == 'tbl':
            from docx.table import Table
            parts.append(table_to_html(Table(child, doc)))

    page_style = """<!DOCTYPE html><html><head><meta charset="utf-8">
    <style>
        body {
            font-family: 'Calibri', 'Segoe UI', sans-serif;
            background: #e8e8e8;
            margin: 0;
            padding: 30px 20px;
        }
        .docx-page {
            background: white;
            max-width: 850px;
            margin: 0 auto;
            padding: 72px 80px;
            box-shadow: 0 4px 24px rgba(0,0,0,0.18);
            min-height: 1100px;
            box-sizing: border-box;
            font-size: 11pt;
            line-height: 1.5;
        }
        h1,h2,h3,h4,h5,h6 { margin: 16px 0 8px 0; }
        p { margin: 0 0 6px 0; }
        table { border-collapse: collapse; width: 100%; margin: 12px 0; }
        td, th { border: 1px solid #ccc; padding: 6px 10px; }
    </style></head><body><div class="docx-page">"""

    return page_style + ''.join(parts) + '</div></body></html>'


@login_required
def preview_merged_document(request, doc_id):
    """
    Convert a merged .docx to styled HTML and serve it inside an iframe.
    Uses python-docx for extraction (works on Windows without LibreOffice).
    Falls back to LibreOffice if available.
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
        raw_html = _docx_to_html(file_path)
        response = HttpResponse(raw_html, content_type='text/html; charset=utf-8')
        response['X-Frame-Options'] = 'SAMEORIGIN'
        return response

    except Exception as e:
        return HttpResponse(
            f"<html><body style='padding:30px;font-family:sans-serif;color:#c05a4a;'>"
            f"<strong>Preview unavailable:</strong> {html.escape(str(e))}"
            f"</body></html>",
            content_type='text/html; charset=utf-8',
            status=200
        )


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
        assigned_ids = get_user_accessible_template_ids(request.user)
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

        response = HttpResponse(raw_html, content_type='text/html; charset=utf-8')
        response['X-Frame-Options'] = 'SAMEORIGIN'
        return response

    except Exception as e:
        # Always return status=200 so the iframe renders the error instead of "refused to connect"
        return HttpResponse(
            f"<p style='padding:30px;color:#c05a4a;font-family:sans-serif;'>"
            f"<strong>Preview unavailable:</strong> {html.escape(str(e))}</p>",
            content_type='text/html; charset=utf-8',
            status=200
        )


@login_required
def preview_template_inner(request, template_id):
    """
    Returns the inner HTML content of a template as JSON for inline preview.
    Uses _docx_to_html_inner (python-docx) — no LibreOffice required.
    Called via AJAX from fill forms to render preview inline without iframe sizing issues.
    """
    if request.user.is_staff:
        template = get_object_or_404(TemplateFile, id=template_id, user=request.user)
    else:
        assigned_ids = get_user_accessible_template_ids(request.user)
        template = get_object_or_404(TemplateFile, id=template_id)
        if not template.assigned_to_all and template_id not in assigned_ids:
            return JsonResponse({'error': 'Access denied'}, status=403)

    if not template.file or not os.path.exists(template.file.path):
        return JsonResponse({'error': 'Template file not found'}, status=404)

    try:
        inner_html = _docx_to_html_inner(template.file.path)
        return JsonResponse({'html': inner_html})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# MANAGE USERS — admin creates / deletes users

from django.contrib.auth.models import User as AuthUser
from template.models import GroupTemplateAssignment, TemplateAssignment, TemplateFile as TFile


@admin_required
def manage_users(request):
    """Admin page: create users (assigned to groups) and assign templates to groups."""
    if request.method == 'POST':
        action = request.POST.get('action')

        # ── Create user group ──
        if action == 'create_group':
            group_name = request.POST.get('group_name', '').strip()
            if not group_name:
                messages.error(request, 'Group name is required.')
            elif UserGroup.objects.filter(created_by=request.user, name=group_name).exists():
                messages.error(request, f'Group "{group_name}" already exists.')
            else:
                UserGroup.objects.create(name=group_name, created_by=request.user)
                messages.success(request, f'Group "{group_name}" created.')
            return redirect('manage_users')

        # ── Delete user group ──
        if action == 'delete_group_user':
            group_id = request.POST.get('group_id')
            grp = get_object_or_404(UserGroup, id=group_id, created_by=request.user)
            grp_name = grp.name
            grp.delete()
            messages.success(request, f'Group "{grp_name}" deleted.')
            return redirect('manage_users')

        # ── Create new user ──
        if action == 'create_user':
            username = request.POST.get('username', '').strip()
            password = request.POST.get('password', '').strip()
            group_ids = request.POST.getlist('group_ids')

            if not username or not password:
                messages.error(request, 'Username and password are required.')
            elif AuthUser.objects.filter(username=username).exists():
                messages.error(request, f'Username "{username}" already exists.')
            else:
                new_user = AuthUser.objects.create_user(
                    username=username, password=password, is_staff=False
                )
                profile = UserProfile.objects.create(
                    user=new_user, created_by=request.user
                )
                selected_groups = UserGroup.objects.filter(
                    id__in=group_ids, created_by=request.user
                )
                if selected_groups.exists():
                    profile.groups.set(selected_groups)
                    grp_label = ', '.join(g.name for g in selected_groups)
                    messages.success(request, f'User "{username}" created in group(s): {grp_label}.')
                else:
                    messages.success(request, f'User "{username}" created.')
            return redirect('manage_users')

        # ── Delete user ──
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

        # ── Change user groups ──
        if action == 'change_user_group':
            user_id   = request.POST.get('user_id')
            group_ids = request.POST.getlist('group_ids')
            profile   = get_object_or_404(UserProfile, user_id=user_id, created_by=request.user)
            selected_groups = UserGroup.objects.filter(
                id__in=group_ids, created_by=request.user
            )
            profile.groups.set(selected_groups)
            if selected_groups.exists():
                grp_label = ', '.join(g.name for g in selected_groups)
                messages.success(request, f'Groups updated for "{profile.user.username}": {grp_label}.')
            else:
                messages.success(request, f'Removed all groups from "{profile.user.username}".')
            return redirect('manage_users')

        # ── Assign templates to groups ──
        if action == 'assign_template':
            group_ids    = request.POST.getlist('group_ids')
            template_ids = request.POST.getlist('template_ids')

            if not group_ids or not template_ids:
                messages.error(request, 'Please select at least one group and one template.')
                return redirect('manage_users')

            assigned_count = 0
            skipped_count  = 0

            for gid in group_ids:
                for tid in template_ids:
                    try:
                        grp_obj  = UserGroup.objects.get(id=gid, created_by=request.user)
                        tmpl_obj = TFile.objects.get(id=tid, user=request.user)
                        obj, created = GroupTemplateAssignment.objects.get_or_create(
                            template=tmpl_obj, group=grp_obj
                        )
                        if created:
                            assigned_count += 1
                        else:
                            skipped_count += 1
                    except (UserGroup.DoesNotExist, TFile.DoesNotExist):
                        pass

            if assigned_count:
                messages.success(request,
                    f'{assigned_count} assignment{"s" if assigned_count != 1 else ""} created'
                    + (f' ({skipped_count} already existed).' if skipped_count else '.')
                )
            elif skipped_count:
                messages.warning(request, 'All selected combinations were already assigned.')
            return redirect('manage_users')

        # ── Revoke template from group ──
        if action == 'revoke_template':
            assignment_id = request.POST.get('assignment_id')
            assignment = get_object_or_404(
                GroupTemplateAssignment,
                id=assignment_id,
                template__user=request.user
            )
            grp_name = assignment.group.name
            tname    = assignment.template.name
            assignment.delete()
            messages.success(request, f'Revoked "{tname}" from group "{grp_name}".')
            return redirect('manage_users')

        # ── Toggle assign_to_all on a template ──
        if action == 'toggle_assign_all':
            template_id = request.POST.get('template_id')
            tmpl = get_object_or_404(TFile, id=template_id, user=request.user)
            tmpl.assigned_to_all = not tmpl.assigned_to_all
            tmpl.save()
            state = 'visible to all users' if tmpl.assigned_to_all else 'restricted'
            messages.success(request, f'"{tmpl.name}" is now {state}.')
            return redirect('manage_users')

    # GET — build context
    my_groups    = UserGroup.objects.filter(created_by=request.user).order_by('name')
    users        = AuthUser.objects.filter(
        is_staff=False,
        profile__created_by=request.user
    ).prefetch_related('profile__groups').order_by('username')
    my_templates = list(TFile.objects.filter(user=request.user).order_by('is_archived', 'name'))

    group_assignments = GroupTemplateAssignment.objects.filter(
        template__user=request.user
    ).select_related('template', 'group').order_by('group__name', 'template__name')

    from collections import defaultdict
    template_group_map = defaultdict(list)
    for a in group_assignments:
        template_group_map[a.template_id].append({
            'group_name': a.group.name,
            'group_id':   a.group_id,
            'assignment_id': a.id,
        })

    for t in my_templates:
        t.assigned_group_list = template_group_map.get(t.id, [])

    return render(request, 'manage_users.html', {
        'users':        users,
        'my_groups':    my_groups,
        'my_templates': my_templates,
    })


@admin_required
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



# FORGOT PASSWORD — sends OTP code to registered admin email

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
    _sender_name = (account.sender_name or '').strip()
    msg['From']    = formataddr((_sender_name, account.display_email)) if _sender_name else account.display_email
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


# EMAIL VIEWS



def _send_via_account(account, from_addr: str, to_addr: str, subject: str, body: str,
                       attachment_path: str, attachment_display_name: str = None):
    """
    Send through *account*'s SMTP credentials.
    The From header uses account.sender_name (if set) so recipients see
    e.g. "HR Department <hr@company.com>" instead of a raw email address.
    """
    msg = MIMEMultipart()
    msg['Subject'] = subject or ''

    # Build "Name <email>" From header using the account's sender_name
    sender_name = (account.sender_name or '').strip()
    if sender_name:
        msg['From'] = formataddr((sender_name, from_addr))
    else:
        msg['From'] = from_addr

    msg['To']      = to_addr
    msg.attach(MIMEText(body or '', 'plain'))

    if attachment_path and os.path.exists(attachment_path):
        # Use the display name (real original name) if provided, else fall back to basename
        filename = attachment_display_name or os.path.basename(attachment_path)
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


def _html_to_docx(html_content, original_path):
    """
    Convert edited HTML back to a .docx file using python-docx.
    Fully guards against NavigableString / non-Tag objects at every level.
    Returns path to a temporary .docx file.
    """
    from docx import Document as DocxDocument
    from docx.shared import Pt
    from bs4 import BeautifulSoup, Tag, NavigableString
    import tempfile

    soup = BeautifulSoup(html_content, 'html.parser')
    doc  = DocxDocument()

    # Remove the default empty paragraph python-docx adds
    for para in list(doc.paragraphs):
        p = para._element
        p.getparent().remove(p)

    def add_runs_from_element(para, el):
        """
        Walk el's children and add styled runs to para.
        Handles NavigableString safely at every level — never calls
        .children on anything that isn't a Tag.
        """
        if not isinstance(el, Tag):
            # Called directly on a text node — just add it
            text = str(el)
            if text.strip():
                para.add_run(text)
            return

        for child in list(el.children):
            if isinstance(child, NavigableString):
                text = str(child)
                if text.strip():
                    para.add_run(text)
            elif isinstance(child, Tag):
                tag = child.name or ''
                if tag in ('strong', 'b'):
                    run = para.add_run(child.get_text())
                    run.bold = True
                elif tag in ('em', 'i'):
                    run = para.add_run(child.get_text())
                    run.italic = True
                elif tag == 'u':
                    run = para.add_run(child.get_text())
                    run.underline = True
                elif tag == 'br':
                    para.add_run('\n')
                elif tag == 'span':
                    run = para.add_run(child.get_text())
                    style = child.get('style', '')
                    if 'font-size' in style:
                        try:
                            pt = float(style.split('font-size:')[1].split('pt')[0].strip())
                            run.font.size = Pt(pt)
                        except Exception:
                            pass
                else:
                    # Unknown inline tag — recurse into its children
                    add_runs_from_element(para, child)
            # anything else (Comment, CData, …) is silently skipped

    # ── Locate the content container ────────────────────────────────
    body = soup.find('body')
    if not isinstance(body, Tag):
        body = soup

    wrapper = body.find(class_='docx-page')
    container = wrapper if isinstance(wrapper, Tag) else body

    # ── Walk top-level block elements ───────────────────────────────
    for el in list(container.children):
        if not isinstance(el, Tag):
            continue          # skip NavigableString whitespace between blocks

        tag = el.name or ''

        if tag in ('p', 'div') and not el.find('table'):
            para = doc.add_paragraph()
            style_attr = el.get('style', '')
            try:
                from docx.enum.text import WD_ALIGN_PARAGRAPH
                s = style_attr.replace(' ', '')
                if 'text-align:center' in s:
                    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                elif 'text-align:right' in s:
                    para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                elif 'text-align:justify' in s:
                    para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            except Exception:
                pass
            add_runs_from_element(para, el)

        elif tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            level = int(tag[1])
            para = doc.add_heading(level=min(level, 9))
            para.clear()
            add_runs_from_element(para, el)

        elif tag == 'table':
            rows = el.find_all('tr')
            if rows:
                cols = max((len(r.find_all(['td', 'th'])) for r in rows), default=1)
                if cols > 0:
                    tbl = doc.add_table(rows=len(rows), cols=cols)
                    tbl.style = 'Table Grid'
                    for ri, row in enumerate(rows):
                        cells = row.find_all(['td', 'th'])
                        for ci, cell in enumerate(cells):
                            if ci < cols:
                                tbl.cell(ri, ci).text = cell.get_text(separator=' ')

        elif tag == 'br':
            doc.add_paragraph()

    # Ensure at least one paragraph so python-docx doesn't produce a corrupt file
    if not doc.paragraphs:
        doc.add_paragraph('')

    tmp = tempfile.NamedTemporaryFile(suffix='.docx', delete=False)
    tmp.close()
    doc.save(tmp.name)
    return tmp.name
 
 
@login_required
def send_document_email(request, doc_id):
    """
    Step 1 — Compose email, edit document, choose attachment format.
    Loads draft from DB if one exists for this doc+user.
    On POST → stores compose data in session and redirects to confirm page.
    """
    if request.user.is_staff:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, template__user=request.user)
    else:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, created_by=request.user)
 
    # Scope to the admin who owns this template (handles both admin and user senders)
    _template_owner = merged_doc.template.user
    accounts     = EmailAccount.objects.filter(created_by=_template_owner, is_active=True)
    first        = accounts.first()
    first_from   = first.display_email if first else ''
    first_acc_id = str(first.id) if first else ''
 
    # Load draft from DB if it exists
    db_draft = EmailDraft.objects.filter(
        merged_doc=merged_doc, created_by=request.user
    ).first()
 
    has_draft = bool(db_draft)
 
    if request.method == 'POST':
        from_email        = request.POST.get('from_email', '').strip()
        to_email          = request.POST.get('to_email', '').strip()
        subject           = request.POST.get('subject', '').strip()
        body              = request.POST.get('body', '').strip()
        attachment_format = request.POST.get('attachment_format', 'docx')
        edited_doc_html   = request.POST.get('edited_doc_html', '').strip()
 
        # Find account_id from from_email
        account_id = ''
        for acc in accounts:
            if acc.display_email == from_email:
                account_id = str(acc.id)
                break
 
        if not all([from_email, to_email]):
            messages.error(request, 'From and To email fields are required.')
            try:
                doc_html = _docx_to_html_inner(merged_doc.file.path)
            except Exception:
                doc_html = '<p style="color:#c05a4a;">Could not load document.</p>'
            # Compute original file name (strip timestamp prefix, strip extension)
            raw_name = os.path.basename(merged_doc.file.name)
            doc_base_name = os.path.splitext(raw_name[17:] if len(raw_name) > 17 else raw_name)[0]
            return render(request, 'send_email.html', {
                'doc': merged_doc, 'accounts': accounts,
                'account_id': account_id, 'from_email': from_email,
                'to_email': to_email, 'subject': subject, 'body': body,
                'attachment_format': attachment_format,
                'doc_html': doc_html,
                'doc_html_json': json.dumps(doc_html),
                'has_draft': has_draft,
                'doc_base_name': doc_base_name,
            })
 
        # Store in session for confirm page
        request.session['email_compose'] = {
            'doc_id':            doc_id,
            'account_id':        account_id,
            'from_email':        from_email,
            'to_email':          to_email,
            'subject':           subject,
            'body':              body,
            'attachment_format': attachment_format,
            'edited_doc_html':   edited_doc_html,
        }
        return redirect(reverse('send_document_email_confirm', args=[doc_id]))
 
    # GET — decide what to show in the editor
    # Priority: session compose (user came back from confirm page) > DB draft > fresh

    session_compose = request.session.get('email_compose', {})
    came_from_confirm = (
        str(session_compose.get('doc_id', '')) == str(doc_id)
    )

    try:
        original_doc_html = _docx_to_html_inner(merged_doc.file.path)
    except Exception:
        original_doc_html = '<p style="color:#c05a4a;">Could not load document preview.</p>'

    if came_from_confirm:
        # Restore exactly what user had typed before going to confirm page
        doc_html      = session_compose.get('edited_doc_html') or original_doc_html
        account_id    = session_compose.get('account_id', first_acc_id)
        from_email    = session_compose.get('from_email', first_from)
        to_email      = session_compose.get('to_email', '')
        subject       = session_compose.get('subject', '')
        body          = session_compose.get('body', '')
        att_format    = session_compose.get('attachment_format', 'docx')
    elif db_draft:
        doc_html      = db_draft.edited_doc_html or original_doc_html
        account_id    = db_draft.account_id or first_acc_id
        from_email    = db_draft.from_email or first_from
        to_email      = db_draft.to_email or ''
        subject       = db_draft.subject or ''
        body          = db_draft.body or ''
        att_format    = db_draft.attachment_format or 'docx'
    else:
        # Fresh page — no defaults for subject/body
        doc_html      = original_doc_html
        account_id    = first_acc_id
        from_email    = first_from
        to_email      = ''
        subject       = ''
        body          = ''
        att_format    = 'docx'

    # Compute the real file name for attachment display (strip 17-char timestamp prefix + extension)
    raw_name = os.path.basename(merged_doc.file.name)
    doc_base_name = os.path.splitext(raw_name[17:] if len(raw_name) > 17 else raw_name)[0]

    return render(request, 'send_email.html', {
        'doc':              merged_doc,
        'accounts':         accounts,
        'account_id':       account_id,
        'from_email':       from_email,
        'to_email':         to_email,
        'subject':          subject,
        'body':             body,
        'attachment_format': att_format,
        'doc_html':         doc_html,
        'doc_html_json':    json.dumps(doc_html),
        'has_draft':        has_draft,
        'doc_base_name':    doc_base_name,
    })
 
 
@login_required
def send_document_email_confirm(request, doc_id):
    """
    Step 2 — Show confirmation page and send on POST.
    """
    if request.user.is_staff:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, template__user=request.user)
    else:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, created_by=request.user)
 
    # Retrieve compose data from session
    compose = request.session.get('email_compose', {})
    if not compose or str(compose.get('doc_id', '')) != str(doc_id):
        return redirect(reverse('send_document_email', args=[doc_id]))
 
    if request.method == 'POST' and request.POST.get('action') == 'send':
        account_id        = request.POST.get('account_id', '').strip()
        from_email        = request.POST.get('from_email', '').strip()
        to_email          = request.POST.get('to_email', '').strip()
        subject           = request.POST.get('subject', '').strip()
        body              = request.POST.get('body', '').strip()
        attachment_format = request.POST.get('attachment_format', 'docx')
        edited_doc_html   = request.POST.get('edited_doc_html', '').strip()
 
        account  = get_object_or_404(EmailAccount, id=account_id, is_active=True)
        success  = True
        error_msg = ''
        tmp_path  = None
 
        try:
            # Build the attachment file
            if edited_doc_html:
                # User edited the document — rebuild docx from HTML
                tmp_docx = _html_to_docx(edited_doc_html, merged_doc.file.path)
            else:
                tmp_docx = merged_doc.file.path
 
            if attachment_format == 'pdf':
                # Convert to PDF
                import tempfile as _tf
                tmp_pdf = _tf.NamedTemporaryFile(suffix='.pdf', delete=False)
                tmp_pdf.close()
                converted = False
                try:
                    from docx2pdf import convert
                    convert(tmp_docx, tmp_pdf.name)
                    if os.path.exists(tmp_pdf.name) and os.path.getsize(tmp_pdf.name) > 0:
                        converted = True
                except Exception:
                    pass
                if not converted:
                    import subprocess as _sp
                    import tempfile as _tf2
                    with _tf2.TemporaryDirectory() as td:
                        r = _sp.run(
                            [r'C:\Program Files\LibreOffice\program\soffice.exe', '--headless', '--convert-to', 'pdf',
                             '--outdir', td, tmp_docx],
                            capture_output=True, timeout=30
                        )
                        pdf_out = os.path.join(td, os.path.splitext(os.path.basename(tmp_docx))[0] + '.pdf')
                        if r.returncode == 0 and os.path.exists(pdf_out):
                            import shutil
                            shutil.copy(pdf_out, tmp_pdf.name)
                            converted = True
                if not converted:
                    raise Exception('PDF conversion failed. Make sure Microsoft Word or LibreOffice is installed on the server.')
                attachment_path = tmp_pdf.name
                tmp_path = tmp_pdf.name
            else:
                attachment_path = tmp_docx
                tmp_path = tmp_docx if tmp_docx != merged_doc.file.path else None

            # Build real attachment display name (strip 17-char timestamp prefix)
            raw_name = os.path.basename(merged_doc.file.name)
            base_name = os.path.splitext(raw_name[17:] if len(raw_name) > 17 else raw_name)[0]
            display_ext = '.pdf' if attachment_format == 'pdf' else '.docx'
            attachment_display_name = base_name + display_ext

            _send_via_account(account, from_email, to_email, subject, body,
                              attachment_path, attachment_display_name)
 
        except Exception as exc:
            success   = False
            error_msg = str(exc)
        finally:
            # Clean up temp files
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass
 
        EmailLog.objects.create(
            merged_doc      = merged_doc,
            sent_by         = request.user,
            account         = account,
            from_email      = from_email,
            to_email        = to_email,
            subject         = subject,
            body            = body,
            edited_doc_html = edited_doc_html,
            success         = success,
            error_message   = error_msg,
        )

        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        if success:
            # Clear session compose data
            request.session.pop('email_compose', None)
            # Delete DB draft so it no longer appears in Drafts list
            EmailDraft.objects.filter(
                merged_doc=merged_doc, created_by=request.user
            ).delete()
            redirect_url = reverse('email_history') + f'?template={merged_doc.template.id}&sent=1&to={to_email}'
            if is_ajax:
                return JsonResponse({'success': True, 'redirect_url': redirect_url, 'to_email': to_email})
            return redirect(redirect_url)
        else:
            # Keep draft in session so user can go back and retry without retyping
            if is_ajax:
                return JsonResponse({'success': False, 'error': error_msg})
            messages.error(request, f'Failed to send email: {error_msg}')
            return redirect(reverse('send_document_email', args=[doc_id]))
 
    # GET — render the confirmation page using session compose data
    compose = request.session.get('email_compose', {})
    if not compose or str(compose.get('doc_id', '')) != str(doc_id):
        # No session data — send back to compose
        return redirect(reverse('send_document_email', args=[doc_id]))

    raw_name = os.path.basename(merged_doc.file.name)
    doc_base_name = os.path.splitext(raw_name[17:] if len(raw_name) > 17 else raw_name)[0]

    return render(request, 'send_email_confirm.html', {
        'doc':               merged_doc,
        'account_id':        compose.get('account_id', ''),
        'from_email':        compose.get('from_email', ''),
        'to_email':          compose.get('to_email', ''),
        'subject':           compose.get('subject', ''),
        'body':              compose.get('body', ''),
        'attachment_format': compose.get('attachment_format', 'docx'),
        'edited_doc_html':   compose.get('edited_doc_html', ''),
        'doc_base_name':     doc_base_name,
    })
 
@login_required
def save_email_draft(request, doc_id):
    """
    AJAX endpoint — save or update an EmailDraft for this doc+user.
    Called by the Save Draft button in send_email.html.
    """
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Method not allowed'}, status=405)
 
    if request.user.is_staff:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, template__user=request.user)
    else:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, created_by=request.user)
 
    account_id        = request.POST.get('account_id', '').strip()
    from_email        = request.POST.get('from_email', '').strip()
    to_email          = request.POST.get('to_email', '').strip()
    subject           = request.POST.get('subject', '').strip()
    body              = request.POST.get('body', '').strip()
    attachment_format = request.POST.get('attachment_format', 'docx').strip()
    edited_doc_html   = request.POST.get('edited_doc_html', '').strip()
 
    try:
        EmailDraft.objects.update_or_create(
            merged_doc=merged_doc,
            created_by=request.user,
            defaults={
                'account_id':        account_id,
                'from_email':        from_email,
                'to_email':          to_email,
                'subject':           subject,
                'body':              body,
                'attachment_format': attachment_format,
                'edited_doc_html':   edited_doc_html,
            }
        )
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})
 
 
@login_required
def delete_email_draft(request, doc_id):
    """
    Delete the draft for this doc+user.
    Supports both POST (from delete button) and GET (from clear draft link).
    Redirects to ?next= param or back to send page.
    """
    if request.user.is_staff:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, template__user=request.user)
    else:
        merged_doc = get_object_or_404(MergedDocument, id=doc_id, created_by=request.user)
 
    EmailDraft.objects.filter(
        merged_doc=merged_doc, created_by=request.user
    ).delete()
 
    next_url = request.GET.get('next') or request.POST.get('next')
    if next_url:
        return redirect(next_url)
 
    messages.success(request, 'Draft deleted.')
    return redirect(reverse('send_document_email', args=[doc_id]))
 
 
@login_required
def email_log_doc_html(request, log_id):
    """
    AJAX — return the edited_doc_html stored in an EmailLog as JSON.
    Falls back to rendering the merged_doc file if no edited HTML was stored.
    """
    from django.db.models import Q
    log = get_object_or_404(
        EmailLog,
        Q(sent_by=request.user) | Q(merged_doc__template__user=request.user),
        id=log_id,
    )

    if log.edited_doc_html:
        return JsonResponse({'html': log.edited_doc_html})

    # No edited HTML stored — render from original merged file
    try:
        html = _docx_to_html_inner(log.merged_doc.file.path)
        return JsonResponse({'html': html})
    except Exception as e:
        import html as html_lib
        return JsonResponse({'html': f'<p style="color:#c05a4a;">Preview unavailable: {html_lib.escape(str(e))}</p>'})


def _docx_to_html_inner(file_path):
    """
    Extract just the inner HTML content from a docx (no full page wrapper).
    Used for the editable area in the compose page.
    """
    from docx import Document
    import html as html_lib
 
    doc = Document(file_path)
    parts = []
 
    def run_to_html(run):
        text = html_lib.escape(run.text)
        if not text:
            return ''
        if run.bold:
            text = f'<strong>{text}</strong>'
        if run.italic:
            text = f'<em>{text}</em>'
        if run.underline:
            text = f'<u>{text}</u>'
        style = []
        if run.font.size:
            style.append(f'font-size:{run.font.size.pt}pt')
        try:
            if run.font.color and run.font.color.type is not None:
                style.append(f'color:#{run.font.color.rgb}')
        except Exception:
            pass
        if style:
            text = f'<span style="{";".join(style)}">{text}</span>'
        return text
 
    def para_to_html(para):
        inner = ''.join(run_to_html(r) for r in para.runs)
        if not inner.strip():
            return '<p>&nbsp;</p>'
        align = ''
        try:
            if para.alignment:
                from docx.enum.text import WD_ALIGN_PARAGRAPH
                if para.alignment == WD_ALIGN_PARAGRAPH.CENTER:
                    align = ' style="text-align:center"'
                elif para.alignment == WD_ALIGN_PARAGRAPH.RIGHT:
                    align = ' style="text-align:right"'
                elif para.alignment == WD_ALIGN_PARAGRAPH.JUSTIFY:
                    align = ' style="text-align:justify"'
        except Exception:
            pass
        if para.style and para.style.name.startswith('Heading'):
            try:
                level = min(max(int(para.style.name.split()[-1]), 1), 6)
            except Exception:
                level = 2
            return f'<h{level}{align}>{inner}</h{level}>'
        return f'<p{align}>{inner}</p>'
 
    def table_to_html(table):
        rows_html = []
        for row in table.rows:
            cells = ''.join(
                f'<td style="border:1px solid #ccc;padding:6px 10px;">'
                f'{"".join(run_to_html(r) for p in cell.paragraphs for r in p.runs)}'
                f'</td>'
                for cell in row.cells
            )
            rows_html.append(f'<tr>{cells}</tr>')
        return '<table style="border-collapse:collapse;width:100%;margin:12px 0;">' + ''.join(rows_html) + '</table>'
 
    body = doc.element.body
    for child in body:
        tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
        if tag == 'p':
            from docx.text.paragraph import Paragraph
            parts.append(para_to_html(Paragraph(child, doc)))
        elif tag == 'tbl':
            from docx.table import Table
            parts.append(table_to_html(Table(child, doc)))
 
    return ''.join(parts)


@login_required
@login_required
def email_log_doc_preview(request, log_id):
    """
    AJAX — returns the document HTML for a specific EmailLog entry as JSON.
    Uses saved edited_doc_html if present, otherwise re-renders from the merged doc file.
    Accessible by: staff who owns the template OR the user who sent the email.
    """
    from mailapp.models import EmailLog as ELog
    from django.db.models import Q

    # Allow access if the user sent the email OR is staff who owns the template
    log = get_object_or_404(
        ELog,
        Q(sent_by=request.user) | Q(merged_doc__template__user=request.user),
        id=log_id,
    )

    if log.edited_doc_html:
        return JsonResponse({'html': log.edited_doc_html})

    # Fall back to rendering from the merged document file
    try:
        html = _docx_to_html_inner(log.merged_doc.file.path)
        return JsonResponse({'html': html})
    except Exception as e:
        import traceback
        return JsonResponse({'error': str(e), 'trace': traceback.format_exc()}, status=500)




@login_required
def email_history(request):
    """All sent emails, filterable by template."""
    from django.db.models import Q
    template_id         = request.GET.get('template')
    selected_from_email = request.GET.get('from_email')
    selected_to_email   = request.GET.get('to_email')
    selected_user       = request.GET.get('user')
    sort_order          = request.GET.get('sort_order', 'desc')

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

    if selected_from_email:
        logs = logs.filter(from_email=selected_from_email)
    if selected_to_email:
        logs = logs.filter(to_email=selected_to_email)
    if selected_user and request.user.is_staff:
        logs = logs.filter(sent_by_id=selected_user)

    logs = logs.order_by('sent_at') if sort_order == 'asc' else logs.order_by('-sent_at')

    if request.user.is_staff:
        scope_q = Q(merged_doc__template__user=request.user)
    else:
        scope_q = Q(sent_by=request.user)

    unique_from_emails = (EmailLog.objects.filter(scope_q)
                          .values_list('from_email', flat=True).distinct().order_by('from_email'))
    unique_to_emails   = (EmailLog.objects.filter(scope_q)
                          .values_list('to_email',   flat=True).distinct().order_by('to_email'))

    from template.models import TemplateFile as TF2
    if request.user.is_staff:
        all_templates = TF2.objects.filter(user=request.user).order_by('name')
    else:
        assigned_ids  = get_user_accessible_template_ids(request.user)
        all_templates = TF2.objects.filter(
            Q(id__in=assigned_ids) | Q(assigned_to_all=True)
        ).order_by('name')

    from django.contrib.auth.models import User as _User
    all_users = _User.objects.filter(
        is_staff=False,
        profile__created_by=request.user
    ).order_by('username') if request.user.is_staff else []

    selected_user_username = None
    if selected_user:
        try:
            selected_user_username = _User.objects.get(id=selected_user).username
        except _User.DoesNotExist:
            pass

    return render(request, 'email_history.html', {
        'logs':                  logs,
        'template':              template,
        'all_templates':         all_templates,
        'unique_from_emails':    unique_from_emails,
        'unique_to_emails':      unique_to_emails,
        'selected_from_email':   selected_from_email,
        'selected_to_email':     selected_to_email,
        'selected_user':         selected_user,
        'selected_user_username': selected_user_username,
        'all_users':             all_users,
        'sort_order':            sort_order,
    })


@login_required
def email_drafts(request):
    """List all email drafts for the current user."""
    if request.user.is_staff:
        drafts = EmailDraft.objects.filter(
            merged_doc__template__user=request.user
        ).select_related('merged_doc', 'merged_doc__template', 'created_by').order_by('-saved_at')
    else:
        drafts = EmailDraft.objects.filter(
            created_by=request.user
        ).select_related('merged_doc', 'merged_doc__template').order_by('-saved_at')
    return render(request, 'email_drafts.html', {'drafts': drafts})


# EMAIL ACCOUNT MANAGEMENT  (admin-only)


@login_required
@admin_required
def manage_email_accounts(request):
    """List this admin's SMTP sending accounts."""
    accounts = EmailAccount.objects.filter(created_by=request.user)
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
        sender_name   = request.POST.get('sender_name', '').strip()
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
            created_by=request.user,
            name=name, provider=provider,
            smtp_host=smtp_host, smtp_port=port,
            use_tls=use_tls, username=username,
            password=password, display_email=display_email,
            sender_name=sender_name,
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
    account = get_object_or_404(EmailAccount, id=account_id, created_by=request.user)

    if request.method == 'POST':
        display_email = request.POST.get('display_email', '').strip()
        sender_name   = request.POST.get('sender_name', '').strip()
        password      = request.POST.get('password', '').strip()
        provider      = request.POST.get('provider', account.provider).strip()

        # Advanced fields — fall back to existing values if not provided
        name      = request.POST.get('name', '').strip()      or account.name
        username  = request.POST.get('username', '').strip()  or account.username
        smtp_host = request.POST.get('smtp_host', '').strip() or account.smtp_host
        smtp_port = request.POST.get('smtp_port', '').strip()
        use_tls   = request.POST.get('use_tls') == 'on'
        is_active = request.POST.get('is_active') == 'on'

        errors = {}
        if not display_email:
            errors['display_email'] = 'Required.'

        try:
            port = int(smtp_port) if smtp_port else account.smtp_port
        except (ValueError, TypeError):
            port = account.smtp_port

        if errors:
            return render(request, 'email_account_edit.html', {
                'account': account,
                'errors': errors,
            })

        account.display_email = display_email
        account.sender_name   = sender_name
        account.provider      = provider
        account.name          = name
        account.username      = username
        account.smtp_host     = smtp_host
        account.smtp_port     = port
        account.use_tls       = use_tls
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
        account = get_object_or_404(EmailAccount, id=account_id, created_by=request.user)
        name = account.name
        account.delete()
        messages.success(request, f'Account "{name}" deleted.')
    return redirect('manage_email_accounts')


@login_required
@admin_required
def email_account_toggle(request, account_id):
    """Toggle is_active — supports AJAX and plain redirect."""
    account = get_object_or_404(EmailAccount, id=account_id, created_by=request.user)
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
    account = get_object_or_404(EmailAccount, id=account_id, created_by=request.user)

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