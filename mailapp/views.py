from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, FileResponse
from .forms import RegisterForm
from template.models import TemplateFile, TemplateField, MergedDocument, MergedField
from .models import FieldPreset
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
        ).select_related('template', 'created_by').prefetch_related('fields')
    else:
        # Regular user sees only merges they created
        merged_docs = MergedDocument.objects.filter(
            created_by=request.user
        ).select_related('template', 'created_by').prefetch_related('fields')

    if template:
        merged_docs = merged_docs.filter(template=template)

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

    # Re-evaluate queryset fresh (avoid stale prefetch cache affecting count)
    merged_docs = list(merged_docs)
    total_files = sum(doc.row_count for doc in merged_docs)

    is_filtered = bool(search_field or search_value or template_id)

    return render(request, 'merge_history.html', {
        'merged_docs': merged_docs,
        'template': template,
        'total_files': total_files,
        'available_fields': available_fields,
        'search_field': search_field,
        'search_value': search_value,
        'is_filtered': is_filtered,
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
        new_value = request.POST.get('preset_value')
        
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
                AuthUser.objects.create_user(
                    username=username,
                    password=password,
                    is_staff=False
                )
                messages.success(request, f'User "{username}" created successfully.')
            return redirect('manage_users')

        # ── Delete user ──────────────────────────────────────────────────
        if action == 'delete_user':
            user_id = request.POST.get('user_id')
            user = get_object_or_404(AuthUser, id=user_id, is_staff=False)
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
    users        = AuthUser.objects.filter(is_staff=False).order_by('username')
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
            messages.success(request, f'Email sent to {to_email} successfully.')
        except Exception as exc:
            success   = False
            error_msg = str(exc)
            messages.error(request, f'Failed to send email: {error_msg}')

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

        if success:
            return redirect(f"{reverse('merge_history')}?template={merged_doc.template.id}")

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