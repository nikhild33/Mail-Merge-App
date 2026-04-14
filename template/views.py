from django.shortcuts import render
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, FileResponse
from .forms import TemplateUploadForm
from .models import TemplateFile, TemplateField, MergedDocument, MergedField, Category, TemplateAssignment, TemplateGroup, TemplateGroupMember
from mailapp.models import FieldPreset
from mailapp.utils import extract_placeholders, merge_docx, get_next_output_filename, generate_single_document
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from django.urls import reverse
from django.db.models import Count
from django.utils.text import slugify
from django.core.files import File
from django.core.files.storage import default_storage
import datetime
import tempfile
import os
import json
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.views.decorators.cache import never_cache
from mailapp.views import admin_required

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


def handle_merge_request(request, template):
    """Handle POST - create merged document (single only)"""
    
    rows_data_json = request.POST.get('rows_data', None)
    
    if rows_data_json:
        rows_data = json.loads(rows_data_json)

        if len(rows_data) >= 1:
            return generate_single_document(template, rows_data[0], created_by=request.user)

    return redirect('fill_fields', template_id=template.id)


@never_cache
@admin_required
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

            if TemplateFile.objects.filter(
                user=request.user,
                name=uploaded_file.name
            ).exists():
                messages.warning(request, f"You have already uploaded '{uploaded_file.name}'")
                return redirect("upload_template")

            template = form.save(commit=False)
            template.user = request.user

            # CATEGORY HANDLING (case-insensitive)
            category_name = request.POST.get("category", "").strip()

            if category_name:
                category = Category.objects.filter(
                    user=request.user,
                    name__iexact=category_name
                ).first()

                if not category:
                    category = Category.objects.create(
                        user=request.user,
                        name=category_name
                    )

                template.category = category

            # Save custom output prefix (sanitised)
            import re as _re
            raw_prefix = request.POST.get('output_prefix', '').strip()
            safe_prefix = _re.sub(r'[^\w\-]', '_', raw_prefix) if raw_prefix else ''
            template.output_prefix = safe_prefix

            template.save()

            # Extract placeholders
            placeholders = extract_placeholders(template.file.path)

            template.fields.all().delete()

            for index, field_name in enumerate(placeholders):
                TemplateField.objects.create(
                    template=template,
                    name=field_name,
                    order=index
                )

            # -------------------------------------------------------
            # CONNECTED TEMPLATE GROUP HANDLING
            # -------------------------------------------------------
            group_name = request.POST.get('group_name', '').strip()
            group_order = request.POST.get('group_order', '1').strip()

            if group_name:
                try:
                    group_order_int = int(group_order)
                except ValueError:
                    group_order_int = 1

                MAX_GROUP_STEPS = 3

                # Get or create the group
                group, created = TemplateGroup.objects.get_or_create(
                    name=group_name,
                    defaults={'created_by': request.user}
                )

                # Check if this template is already in the group
                if TemplateGroupMember.objects.filter(group=group, template=template).exists():
                    messages.warning(request, f"Template is already in group '{group_name}'.")

                # Check if the group is already full (max 3 steps)
                elif group.members.count() >= MAX_GROUP_STEPS:
                    messages.error(
                        request,
                        f"Group '{group_name}' already has {MAX_GROUP_STEPS} templates (the maximum). "
                        f"Cannot add more steps to this group."
                    )

                # Check if the chosen step order is already taken
                elif TemplateGroupMember.objects.filter(group=group, order=group_order_int).exists():
                    taken_template = TemplateGroupMember.objects.get(
                        group=group, order=group_order_int
                    ).template.name
                    messages.error(
                        request,
                        f"Step {group_order_int} in group '{group_name}' is already taken by "
                        f"'{taken_template}'. Please choose a different step."
                    )

                else:
                    TemplateGroupMember.objects.create(
                        group=group,
                        template=template,
                        order=group_order_int
                    )
                    action = "created and linked to" if created else "linked to"
                    messages.success(request, f"Template '{template.name}' uploaded and {action} group '{group_name}'!")
            else:
                messages.success(request, f"Template '{uploaded_file.name}' uploaded successfully!")

            return redirect("existing_template")

    else:
        form = TemplateUploadForm()
    
    categories = Category.objects.filter(user=request.user)
    existing_groups = TemplateGroup.objects.filter(
        created_by=request.user
    ).prefetch_related('members__template').order_by('name')

    # Annotate each group with its taken step numbers and whether it is full
    MAX_GROUP_STEPS = 3
    for g in existing_groups:
        g.taken_steps = list(g.members.values_list('order', flat=True))
        g.is_full = len(g.taken_steps) >= MAX_GROUP_STEPS
        g.available_steps = [s for s in [1, 2, 3] if s not in g.taken_steps]

    return render(request, "upload_template.html", {
        "form": form,
        "categories": categories,
        "existing_groups": existing_groups,
        "max_group_steps": MAX_GROUP_STEPS,
    })


@never_cache
@login_required
def existing_template(request):
    if request.user.is_staff:
        templates = TemplateFile.objects.filter(
            user=request.user
        ).select_related('category')
        categories = Category.objects.filter(user=request.user)
    else:
        individually_assigned_ids = TemplateAssignment.objects.filter(
            user=request.user
        ).values_list('template_id', flat=True)
        from django.db.models import Q
        templates = TemplateFile.objects.filter(
            Q(id__in=individually_assigned_ids) | Q(assigned_to_all=True)
        ).select_related('category')
        categories = Category.objects.filter(
            id__in=templates.values_list('category_id', flat=True)
        )

    category_id = request.GET.get('category')
    sort_by = request.GET.get('sort', '-id')

    if category_id and category_id.isdigit():
        templates = templates.filter(category_id=int(category_id))

    valid_sort_fields = ['id', '-id', 'name', '-name', 'category__name', '-category__name']
    if sort_by in valid_sort_fields:
        templates = templates.order_by(sort_by)
    else:
        templates = templates.order_by('-id')

    return render(request, "existing_template.html", {
        "templates": templates,
        "categories": categories,
    })


@login_required
def fill_fields(request, template_id):
    """Main view - delegates to helpers"""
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
        return handle_merge_request(request, template)
    
    return handle_field_form(request, template)


# =======================================================================
# CONNECTED TEMPLATES — GROUP MERGE FLOW
# =======================================================================

@login_required
def group_next_template(request, group_id, source_doc_id):
    """
    Called when user selects people from merge history and clicks
    'Use for Next Template'. Carries their field data into the next
    template's fill form, pre-populating matching fields.

    GET  → show the fill form for the next template, pre-filled
    POST → generate the document and save it under the same group
    """
    group = get_object_or_404(TemplateGroup, id=group_id)
    source_doc = get_object_or_404(MergedDocument, id=source_doc_id)

    # Find the next template in the group after the source doc's template
    next_template = group.next_template(source_doc.template)
    if not next_template:
        messages.error(request, "No next template found in this group.")
        return redirect('merge_history')

    # Get field values from the source merged document
    source_fields = {
        f.name: f.value
        for f in source_doc.fields.all()
    }

    if request.method == "POST":
        # Collect submitted values and generate document
        placeholders = extract_placeholders(next_template.file.path)
        field_values = {p: request.POST.get(p, "") for p in placeholders}

        # Generate document and attach to the same group
        output_path = tempfile.mktemp(prefix="merged_group_", suffix=".docx")
        merge_docx(next_template.file.path, field_values, output_path)

        output_filename = get_next_output_filename(next_template)
        summary = " | ".join(list(field_values.values())[:3])

        merged_doc = MergedDocument.objects.create(
            template=next_template,
            created_by=request.user,
            group=group,
            source_doc=source_doc,  # Links back to the source — enables has_generated_next
            row_count=1,
            summary=summary,
        )

        for name, value in field_values.items():
            MergedField.objects.create(
                merged_doc=merged_doc,
                name=name,
                value=value
            )

        with open(output_path, "rb") as f:
            merged_doc.file.save(output_filename, ContentFile(f.read()), save=True)

        messages.success(request, f"Document generated successfully under group '{group.name}'!")
        # Redirect to merge history filtered to the next template — no auto-download
        return redirect(f"{reverse('merge_history')}?template={next_template.id}")

    # GET — build fields with pre-filled values from source doc
    placeholders = extract_placeholders(next_template.file.path)
    fields_with_presets = {
        field.name: field
        for field in next_template.fields.prefetch_related('presets').all()
    }

    fields_data = []
    for placeholder in placeholders:
        display_name = placeholder.replace("_", " ").title()
        matching_field = fields_with_presets.get(placeholder)
        preset_values = []
        if matching_field and matching_field.presets.exists():
            preset_values = list(matching_field.presets.values_list('value', flat=True))

        # Pre-fill from source doc if the field name matches
        prefilled_value = source_fields.get(placeholder, "")

        fields_data.append({
            'raw_name': placeholder,
            'display_name': display_name,
            'presets': preset_values,
            'prefilled_value': prefilled_value,
        })

    return render(request, "group_fill_form.html", {
        "group": group,
        "template": next_template,
        "source_doc": source_doc,
        "fields_data": fields_data,
    })


@login_required
def group_bulk_next(request, group_id):
    """
    Called from merge_history when user ticks multiple docs and clicks
    'Use for Next Template'. Generates next-template documents for all
    selected source docs in one go.

    POST body: selected_doc_ids (list of MergedDocument IDs)
    """
    if request.method != "POST":
        return redirect('merge_history')

    group = get_object_or_404(TemplateGroup, id=group_id)
    selected_ids = request.POST.getlist('selected_doc_ids')

    if not selected_ids:
        messages.warning(request, "No documents selected.")
        return redirect('merge_history')

    source_docs = MergedDocument.objects.filter(id__in=selected_ids).select_related('template')

    # All source docs should belong to the same template — use the first
    first_doc = source_docs.first()
    if not first_doc:
        messages.error(request, "Selected documents not found.")
        return redirect('merge_history')

    next_template = group.next_template(first_doc.template)
    if not next_template:
        messages.error(request, "No next template found in this group.")
        return redirect('merge_history')

    placeholders = extract_placeholders(next_template.file.path)

    # Collect all field data from selected docs — pass as prefill to fill form
    prefill_list = []
    for doc in source_docs:
        doc_fields = {f.name: f.value for f in doc.fields.all()}
        prefill_list.append({
            'doc_id': doc.id,
            'doc_name': os.path.basename(doc.file.name) if doc.file else f"Doc {doc.id}",
            'fields': doc_fields,
        })

    fields_with_presets = {
        field.name: field
        for field in next_template.fields.prefetch_related('presets').all()
    }

    fields_data = []
    for placeholder in placeholders:
        display_name = placeholder.replace("_", " ").title()
        matching_field = fields_with_presets.get(placeholder)
        preset_values = []
        if matching_field and matching_field.presets.exists():
            preset_values = list(matching_field.presets.values_list('value', flat=True))

        fields_data.append({
            'raw_name': placeholder,
            'display_name': display_name,
            'presets': preset_values,
        })

    # Build prefill_json: {str(doc_id): {field_name: value}}
    # JS uses this to pre-populate inputs on the bulk fill form
    prefill_json = json.dumps({
        str(p["doc_id"]): p["fields"]
        for p in prefill_list
    })

    return render(request, "group_bulk_fill_form.html", {
        "group": group,
        "next_template": next_template,
        "prefill_list": prefill_list,
        "fields_data": fields_data,
        "selected_ids_json": json.dumps([int(i) for i in selected_ids]),
        "prefill_json": prefill_json,
    })


@login_required
def group_bulk_generate(request, group_id):
    """
    POST handler — generates next-template docs for each selected person.
    Each person gets their own filled form submitted individually.
    """
    if request.method != "POST":
        return redirect('merge_history')

    group = get_object_or_404(TemplateGroup, id=group_id)
    selected_ids_json = request.POST.get('selected_ids_json', '[]')
    try:
        selected_ids = json.loads(selected_ids_json)
    except Exception:
        selected_ids = []

    source_docs = MergedDocument.objects.filter(id__in=selected_ids).select_related('template')
    first_doc = source_docs.first()
    if not first_doc:
        messages.error(request, "Source documents not found.")
        return redirect('merge_history')

    next_template = group.next_template(first_doc.template)
    if not next_template:
        messages.error(request, "No next template found in this group.")
        return redirect('merge_history')

    placeholders = extract_placeholders(next_template.file.path)
    generated_count = 0

    for doc in source_docs:
        # Build field values: start with source doc's fields, override with form input
        source_fields = {f.name: f.value for f in doc.fields.all()}
        field_values = {}
        for placeholder in placeholders:
            # Form submits per-doc fields as: field_{doc_id}_{placeholder}
            form_key = f"field_{doc.id}_{placeholder}"
            if form_key in request.POST:
                field_values[placeholder] = request.POST.get(form_key, "")
            else:
                field_values[placeholder] = source_fields.get(placeholder, "")

        output_path = tempfile.mktemp(prefix="merged_group_bulk_", suffix=".docx")
        merge_docx(next_template.file.path, field_values, output_path)

        output_filename = get_next_output_filename(next_template)
        summary = " | ".join(list(field_values.values())[:3])

        merged_doc = MergedDocument.objects.create(
            template=next_template,
            created_by=request.user,
            group=group,
            source_doc=source_doc,  # Links back to the source — enables has_generated_next
            row_count=1,
            summary=summary,
        )

        for name, value in field_values.items():
            MergedField.objects.create(
                merged_doc=merged_doc,
                name=name,
                value=value
            )

        with open(output_path, "rb") as f:
            merged_doc.file.save(output_filename, ContentFile(f.read()), save=True)

        generated_count += 1

    messages.success(
        request,
        f"{generated_count} document{'s' if generated_count != 1 else ''} generated "
        f"under group '{group.name}'!"
    )
    return redirect(f"{reverse('merge_history')}?group={group_id}")


@login_required
def multi_merge_category(request):
    if request.user.is_staff:
        categories = Category.objects.filter(
            user=request.user,
            templates__isnull=False
        ).distinct().order_by('name')
    else:
        from django.db.models import Q
        assigned_ids = TemplateAssignment.objects.filter(
            user=request.user
        ).values_list('template_id', flat=True)
        accessible_templates = TemplateFile.objects.filter(
            Q(id__in=assigned_ids) | Q(assigned_to_all=True)
        )
        categories = Category.objects.filter(
            id__in=accessible_templates.values_list('category_id', flat=True)
        ).distinct().order_by('name')

    return render(request, 'category.html', {
        'categories': categories
    })

@login_required
def multi_merge_templates(request):
    category = request.GET.get('category')
    if request.user.is_staff:
        templates = TemplateFile.objects.filter(category=category, user=request.user)
    else:
        from django.db.models import Q
        assigned_ids = TemplateAssignment.objects.filter(
            user=request.user
        ).values_list('template_id', flat=True)
        templates = TemplateFile.objects.filter(
            category=category
        ).filter(
            Q(id__in=assigned_ids) | Q(assigned_to_all=True)
        )

    return render(request, 'select_templates.html', {
        'templates': templates,
        'category': category
    })


@login_required
def multi_merge_load(request):

    template_ids = (
        request.POST.getlist('templates')
        if 'generate' not in request.POST
        else request.POST.getlist('template_ids')
    )

    if request.user.is_staff:
        templates = TemplateFile.objects.filter(id__in=template_ids, user=request.user)
    else:
        from django.db.models import Q
        assigned_ids = TemplateAssignment.objects.filter(
            user=request.user
        ).values_list('template_id', flat=True)
        templates = TemplateFile.objects.filter(
            id__in=template_ids
        ).filter(
            Q(id__in=assigned_ids) | Q(assigned_to_all=True)
        )

    if request.method == "POST" and "generate" not in request.POST:

        combined_fields = {}

        for template in templates:
            for field in template.fields.prefetch_related('presets').all():

                if field.name not in combined_fields:
                    combined_fields[field.name] = {
                        "name": field.name,
                        "presets": set()
                    }

                for preset in field.presets.all():
                    combined_fields[field.name]["presets"].add(preset.value)

        fields_data = []
        for field in combined_fields.values():
            fields_data.append({
                "name": field["name"],
                "presets": sorted(list(field["presets"]))
            })

        return render(request, 'fill_form.html', {
            'templates': templates,
            'fields': fields_data,
            'template_ids': template_ids
        })

    if request.method == "POST" and "generate" in request.POST:

        field_values = {}
        all_field_names = set(
            f.name for t in templates for f in t.fields.all()
        )

        for field_name in all_field_names:
            field_values[field_name] = request.POST.get(field_name, "")

        for template in templates:

            data = {
                f.name: field_values.get(f.name, "")
                for f in template.fields.all()
            }

            merged_file_path = merge_docx(template.file.path, data)
            output_filename = get_next_output_filename(template)

            merged_doc = MergedDocument.objects.create(
                template=template,
                created_by=request.user,
                row_count=1,
                summary=str(data)
            )

            with open(merged_file_path, 'rb') as f:
                merged_doc.file.save(
                    output_filename,
                    File(f),
                    save=True
                )

            for name, value in data.items():
                MergedField.objects.create(
                    merged_doc=merged_doc,
                    name=name,
                    value=value
                )

        return redirect('dashboard')



# =======================================================================
# GROUP HISTORY — shows all merges grouped by TemplateGroup
# =======================================================================

@login_required
def group_history(request):
    """
    Group history page — similar to email history.
    Filterable by group (dropdown). When arriving from merge history
    with ?template=<id>, auto-filters to the group that template belongs to.
    Each group shows 6 docs per step by default; JS handles show more/less.
    """
    from django.db.models import Q

    # --- Resolve accessible groups for this user ---
    if request.user.is_staff:
        all_groups = TemplateGroup.objects.filter(
            created_by=request.user
        ).prefetch_related('members__template').order_by('name')
    else:
        assigned_ids = TemplateAssignment.objects.filter(
            user=request.user
        ).values_list('template_id', flat=True)
        accessible_ids = list(assigned_ids) + list(
            TemplateFile.objects.filter(assigned_to_all=True).values_list('id', flat=True)
        )
        group_ids = TemplateGroupMember.objects.filter(
            template_id__in=accessible_ids
        ).values_list('group_id', flat=True).distinct()
        all_groups = TemplateGroup.objects.filter(
            id__in=group_ids
        ).prefetch_related('members__template').order_by('name')

    # --- Filter by template param (coming from merge history) ---
    # Find which group the template belongs to and pre-select it
    template_id = request.GET.get('template')
    preselected_group_id = None
    if template_id:
        membership = TemplateGroupMember.objects.filter(
            template_id=template_id
        ).select_related('group').first()
        if membership:
            preselected_group_id = str(membership.group.id)

    # --- Filter by selected group dropdown ---
    selected_group_id = request.GET.get('group') or preselected_group_id
    selected_group = None

    if selected_group_id:
        groups = all_groups.filter(id=selected_group_id)
        try:
            selected_group = all_groups.get(id=selected_group_id)
        except Exception:
            pass
    else:
        groups = all_groups

    # --- Build group_data with steps and docs ---
    group_data = []
    for group in groups:
        steps = []
        for member in group.members.order_by('order'):
            if request.user.is_staff:
                docs = MergedDocument.objects.filter(
                    template=member.template,
                    template__user=request.user,
                    group=group,
                ).select_related('created_by').prefetch_related('next_docs').order_by('-created_at')
            else:
                docs = MergedDocument.objects.filter(
                    template=member.template,
                    created_by=request.user,
                    group=group,
                ).select_related('created_by').prefetch_related('next_docs').order_by('-created_at')

            doc_list = list(docs)
            steps.append({
                'order': member.order,
                'template': member.template,
                'docs': doc_list,
                'doc_count': len(doc_list),
            })

        # For Step 1, also query source docs (group=None) to show which have
        # had next templates generated from them
        step1_member = group.members.order_by('order').first()
        step1_source_docs = []
        if step1_member:
            if request.user.is_staff:
                step1_source_docs = list(MergedDocument.objects.filter(
                    template=step1_member.template,
                    template__user=request.user,
                    group__isnull=True,
                ).select_related('created_by').prefetch_related('next_docs').order_by('-created_at'))
            else:
                step1_source_docs = list(MergedDocument.objects.filter(
                    template=step1_member.template,
                    created_by=request.user,
                    group__isnull=True,
                ).select_related('created_by').prefetch_related('next_docs').order_by('-created_at'))

            # Attach has_generated_next flag
            for d in step1_source_docs:
                d.has_generated_next = d.next_docs.exists()

        group_data.append({
            'group': group,
            'steps': steps,
            'total_docs': sum(s['doc_count'] for s in steps),
            'step1_source_docs': step1_source_docs,
            'step1_template': step1_member.template if step1_member else None,
        })

    return render(request, 'group_history.html', {
        'group_data': group_data,
        'all_groups': all_groups,
        'selected_group': selected_group,
        'selected_group_id': selected_group_id or '',
        'template_id': template_id or '',
    })


@login_required
def doc_chain_history(request, source_doc_id):
    """
    Shows the full chain of documents linked to a source doc.
    Works even when called from a middle or last step — walks back
    to the root (step-1) doc first, then builds the chain forward.
    Each chain step carries next-template info so the template can
    render a "Next Template" button for every non-last step.
    """
    import json as _json
    from template.models import TemplateGroupMember

    # ── 1. Fetch the requested doc (access-scoped) ────────────────────
    if request.user.is_staff:
        entry_doc = get_object_or_404(
            MergedDocument, id=source_doc_id,
            template__user=request.user
        )
    else:
        entry_doc = get_object_or_404(
            MergedDocument, id=source_doc_id,
            created_by=request.user
        )

    # ── 2. Walk backwards to find the root (step-1) doc ───────────────
    root_doc = entry_doc
    seen = {root_doc.id}
    while root_doc.source_doc_id:
        parent = root_doc.source_doc
        if parent.id in seen:
            break  # guard against circular refs
        seen.add(parent.id)
        root_doc = parent

    # ── 3. Build chain forward from root ──────────────────────────────
    chain = [root_doc]
    # Walk next_docs recursively (each step has at most one next doc per chain)
    current = root_doc
    for _ in range(20):  # safety cap
        next_doc = current.next_docs.select_related(
            'template', 'created_by'
        ).prefetch_related('fields').order_by('created_at').first()
        if not next_doc:
            break
        chain.append(next_doc)
        current = next_doc

    # ── 4. Resolve group ──────────────────────────────────────────────
    group = root_doc.group
    if not group:
        for doc in chain:
            if doc.group:
                group = doc.group
                break

    # ── 5. Determine ordered templates in the group ───────────────────
    ordered_templates = []
    if group:
        ordered_templates = group.ordered_templates()  # list of TemplateFile

    # ── 6. Annotate each chain doc ────────────────────────────────────
    for i, doc in enumerate(chain):
        doc.field_values = list(doc.fields.all())
        doc.field_values_json = _json.dumps([
            {'name': f.name, 'value': f.value}
            for f in doc.field_values
        ])
        # Has the next template doc already been generated for this step?
        doc.has_generated_next = doc.next_docs.exists()

        # Is there a next template in the group sequence?
        if group:
            next_t = group.next_template(doc.template)
            doc.next_template_obj = next_t          # None for the last step
            doc.has_next_template  = next_t is not None
            doc.template_group_id  = group.id
        else:
            doc.next_template_obj = None
            doc.has_next_template  = False
            doc.template_group_id  = ''

    return render(request, 'doc_chain_history.html', {
        'source_doc':        root_doc,
        'chain':             chain,
        'group':             group,
        'ordered_templates': ordered_templates,
        'total_steps':       len(ordered_templates) if ordered_templates else len(chain),
    })

@admin_required
def overview(request):

    total_templates = TemplateFile.objects.count()
    total_merged_docs = MergedDocument.objects.count()
    start_of_month = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    merges_this_month = MergedDocument.objects.filter(
        created_at__gte=start_of_month
    ).count()
    # Exclude superusers and staff (admins) from the user count
    total_users = User.objects.filter(is_active=True, is_staff=False, is_superuser=False).count()

    recent_templates = TemplateFile.objects.select_related('user', 'category').order_by('-uploaded_at')[:5]
    recent_merges = MergedDocument.objects.select_related(
        'template', 'template__user', 'created_by'
    ).order_by('-created_at')[:5]

    category_stats = (
        TemplateFile.objects
        .values('category__name')
        .annotate(
            template_count=Count('id', distinct=True),
            merge_count=Count('merged_documents', distinct=True)
        )
        .order_by('category__name')
    )

    template_usage = (
        TemplateFile.objects
        .select_related('user')
        .annotate(merge_count=Count('merged_documents'))
        .order_by('-merge_count')
    )

    most_used_template = template_usage.first()
    least_used_template = template_usage.last()

    field_usage = (
        MergedField.objects
        .values('name')
        .annotate(usage_count=Count('id'))
        .order_by('-usage_count')
    )

    most_common_field = field_usage.first()

    templates_with_most_fields = (
        TemplateFile.objects
        .select_related('user')
        .annotate(field_count=Count('fields'))
        .order_by('-field_count')[:5]
    )

    all_public_count = TemplateFile.objects.filter(assigned_to_all=True).count()

    from django.db.models import IntegerField, Value
    from django.db.models.functions import Coalesce

    assigned_counts = (
        TemplateAssignment.objects
        .values('user_id')
        .annotate(individual_count=Count('id', distinct=True))
    )
    assigned_map = {row['user_id']: row['individual_count'] for row in assigned_counts}

    raw_users = (
        User.objects
        .filter(is_active=True, is_staff=False)
        .annotate(merge_count=Count('created_merges', distinct=True))
        .order_by('-merge_count')
    )

    user_stats = []
    for u in raw_users:
        individual = assigned_map.get(u.id, 0)
        u.template_count = individual + all_public_count
        user_stats.append(u)

    # ── Email history overview ──────────────────────────────────────────────
    from mailapp.models import EmailLog
    recent_emails = (
        EmailLog.objects
        .filter(merged_doc__template__user=request.user)
        .select_related('merged_doc', 'merged_doc__template', 'sent_by', 'account')
        .order_by('-sent_at')[:10]
    )
    total_emails_sent = EmailLog.objects.filter(
        merged_doc__template__user=request.user
    ).count()
    emails_this_month = EmailLog.objects.filter(
        merged_doc__template__user=request.user,
        sent_at__gte=start_of_month
    ).count()
    email_success_count = EmailLog.objects.filter(
        merged_doc__template__user=request.user,
        success=True
    ).count()
    email_fail_count = EmailLog.objects.filter(
        merged_doc__template__user=request.user,
        success=False
    ).count()

    context = {
        "total_templates": total_templates,
        "total_merged_docs": total_merged_docs,
        "merges_this_month": merges_this_month,
        "total_users": total_users,

        "recent_templates": recent_templates,
        "recent_merges": recent_merges,

        "category_stats": category_stats,

        "template_usage": template_usage,
        "most_used_template": most_used_template,
        "least_used_template": least_used_template,

        "most_common_field": most_common_field,
        "templates_with_most_fields": templates_with_most_fields,

        "user_stats": user_stats,

        # Email history
        "recent_emails": recent_emails,
        "total_emails_sent": total_emails_sent,
        "emails_this_month": emails_this_month,
        "email_success_count": email_success_count,
        "email_fail_count": email_fail_count,
    }

    return render(request, "overview.html", context)