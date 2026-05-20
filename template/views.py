from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import  FileResponse
from .forms import TemplateUploadForm
from .models import TemplateFile, TemplateField, MergedDocument, MergedField, Category, TemplateAssignment, GroupTemplateAssignment, TemplateGroup, TemplateGroupMember
from mailapp.utils import extract_placeholders, merge_docx, get_next_output_filename, generate_single_document, format_date_fields
from django.contrib import messages
from django.utils import timezone
from django.urls import reverse
from django.db.models import Count
from django.core.files import File
import tempfile
import json
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from mailapp.utils import get_user_accessible_template_ids, user_can_access_template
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

           
            # CONNECTED TEMPLATE GROUP HANDLING
   
            group_name = request.POST.get('group_name', '').strip()
            group_order = request.POST.get('group_order', '1').strip()

            if group_name:
                try:
                    group_order_int = int(group_order)
                except ValueError:
                    group_order_int = 1

                MAX_GROUP_STEPS = 10

                # Get or create the group — scoped to this admin only
                group, created = TemplateGroup.objects.get_or_create(
                    name=group_name,
                    created_by=request.user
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
    existing_groups = TemplateGroup.objects.filter(created_by=request.user).prefetch_related('members__template').order_by('name')

    # Annotate each group with its taken step numbers and whether it is full
    MAX_GROUP_STEPS = 10
    for g in existing_groups:
        g.taken_steps = list(g.members.values_list('order', flat=True))
        g.is_full = len(g.taken_steps) >= MAX_GROUP_STEPS
        g.available_steps = [s for s in range(1, MAX_GROUP_STEPS + 1) if s not in g.taken_steps]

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
            user=request.user, is_archived=False
        ).select_related('category')
        categories = Category.objects.filter(user=request.user)
    else:
        individually_assigned_ids = get_user_accessible_template_ids(request.user)
        from django.db.models import Q
        # Find which admin(s) created this user — scope assigned_to_all to that admin only
        from mailapp.models import UserProfile as _UP
        try:
            _admin = _UP.objects.get(user=request.user).created_by
            _admin_filter = Q(user=_admin, assigned_to_all=True)
        except _UP.DoesNotExist:
            _admin_filter = Q(pk__in=[])  # empty
        templates = TemplateFile.objects.filter(
            Q(id__in=individually_assigned_ids) | _admin_filter,
            is_archived=False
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
    if request.user.is_staff:
        template = get_object_or_404(TemplateFile, id=template_id, user=request.user)
    else:
        # Check both group-based AND individual assignments so that
        # archived templates (which keep their assignments) remain mergeable
        from template.models import TemplateAssignment as _TA
        group_ids = get_user_accessible_template_ids(request.user)
        individual_ids = set(
            _TA.objects.filter(user=request.user)
            .values_list('template_id', flat=True)
        )
        all_accessible_ids = group_ids | individual_ids
        template = get_object_or_404(TemplateFile, id=template_id)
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
        return handle_merge_request(request, template)
    
    return handle_field_form(request, template)



# CONNECTED TEMPLATES — GROUP MERGE FLOW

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

    # ── Access check: regular users must have the next template assigned ──
    if not request.user.is_staff:
        has_access = user_can_access_template(request.user, next_template)
        if not has_access:
            messages.error(
                request,
                f"You don't have access to the next step template "
                f"'{next_template.name}'. Please contact your admin."
            )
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
        field_values = format_date_fields(field_values)

        # Generate document and attach to the same group
        output_path = tempfile.mktemp(prefix="merged_group_", suffix=".docx")
        merge_docx(next_template.file.path, field_values, output_path)

        output_filename = get_next_output_filename(next_template)
        summary = " | ".join(list(field_values.values())[:3])

        merged_doc = MergedDocument.objects.create(
            template=next_template,
            created_by=request.user,
            group=group,
            source_doc=source_doc,  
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
def multi_merge_category(request):
    if request.user.is_staff:
        categories = Category.objects.filter(
            user=request.user,
            templates__isnull=False
        ).distinct().order_by('name')
    else:
        from django.db.models import Q
        assigned_ids = get_user_accessible_template_ids(request.user)
        from mailapp.models import UserProfile as _UP2
        try:
            _admin2 = _UP2.objects.get(user=request.user).created_by
            _admin_q2 = Q(user=_admin2, assigned_to_all=True)
        except _UP2.DoesNotExist:
            _admin_q2 = Q(pk__in=[])
        accessible_templates = TemplateFile.objects.filter(
            Q(id__in=assigned_ids) | _admin_q2,
            is_archived=False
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
        templates = TemplateFile.objects.filter(category=category, user=request.user, is_archived=False)
    else:
        from django.db.models import Q
        assigned_ids = get_user_accessible_template_ids(request.user)
        from mailapp.models import UserProfile as _UP3
        try:
            _admin3 = _UP3.objects.get(user=request.user).created_by
            _admin_q3 = Q(user=_admin3, assigned_to_all=True)
        except _UP3.DoesNotExist:
            _admin_q3 = Q(pk__in=[])
        templates = TemplateFile.objects.filter(
            category=category, is_archived=False
        ).filter(
            Q(id__in=assigned_ids) | _admin_q3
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
        templates = TemplateFile.objects.filter(id__in=template_ids, user=request.user, is_archived=False)
    else:
        from django.db.models import Q
        assigned_ids = get_user_accessible_template_ids(request.user)
        from mailapp.models import UserProfile as _UP4
        try:
            _admin4 = _UP4.objects.get(user=request.user).created_by
            _admin_q4 = Q(user=_admin4, assigned_to_all=True)
        except _UP4.DoesNotExist:
            _admin_q4 = Q(pk__in=[])
        templates = TemplateFile.objects.filter(
            id__in=template_ids, is_archived=False
        ).filter(
            Q(id__in=assigned_ids) | _admin_q4
        )

    if request.method == "POST" and "generate" not in request.POST:

        #  Force-evaluate so queryset can be iterated multiple times 
        templates_list = list(templates)

        #  Per-template field name sets 
        template_field_sets = {}   # {template: set_of_field_names}
        for tmpl in templates_list:
            tmpl_fields = list(tmpl.fields.prefetch_related('presets').all())
            tmpl._cached_fields = tmpl_fields          # reuse below
            template_field_sets[tmpl] = {f.name for f in tmpl_fields}

        #  Common fields: appear in ALL selected templates 
        if template_field_sets:
            common_field_names = set.intersection(*template_field_sets.values())
        else:
            common_field_names = set()

        #  Per-template info for the summary panel 
        template_info = []
        for tmpl in templates_list:
            template_info.append({
                'id': tmpl.id,
                'name': tmpl.name,
                'field_count': len(template_field_sets[tmpl]),
                'field_names': sorted(template_field_sets[tmpl]),
            })

        #  Combine all fields (union) with presets 
        combined_fields = {}
        for tmpl in templates_list:
            for field in tmpl._cached_fields:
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
                "presets": sorted(list(field["presets"])),
                "is_common": field["name"] in common_field_names,
            })

        total_fields      = len(fields_data)
        total_common_fields = len(common_field_names)
        total_unique_only = total_fields - total_common_fields
        

        return render(request, 'fill_form.html', {
            'templates': templates_list,
            'fields': fields_data,
            'template_ids': template_ids,
            'template_info': template_info,
            'total_unique_fields': total_fields,      
            'total_common_fields': total_common_fields,
            'total_unique_only': total_unique_only,     
            'selected_template_count': len(templates_list),
            'category_id': templates_list[0].category_id if templates_list else '',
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
            data = format_date_fields(data)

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

    # GET request or anything else — redirect back to template selection
    return redirect('multi_merge_templates')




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

    #  1. Fetch the requested doc (access-scoped) 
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

    #  2. Walk backwards to find the root (step-1) doc 
    root_doc = entry_doc
    seen = {root_doc.id}
    while root_doc.source_doc_id:
        parent = root_doc.source_doc
        if parent.id in seen:
            break  # guard against circular refs
        seen.add(parent.id)
        root_doc = parent

    #  3. Build chain forward from root 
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

    #  4. Resolve group 
    group = root_doc.group
    if not group:
        for doc in chain:
            if doc.group:
                group = doc.group
                break

    #  5. Determine ordered templates in the group 
    ordered_templates = []
    if group:
        ordered_templates = group.ordered_templates()  # list of TemplateFile

    #  6. Annotate each chain doc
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
            doc.has_next_template = next_t is not None
            doc.next_template_obj = next_t
            doc.template_group_id = group.id
            # For regular users: check if they have access to the next template
            if next_t and not request.user.is_staff:
                doc.next_template_blocked = not user_can_access_template(request.user, next_t)
            else:
                doc.next_template_blocked = False
        else:
            doc.next_template_obj = None
            doc.has_next_template  = False
            doc.next_template_blocked = False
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
    """Overview / stats page — all data scoped strictly to this admin and their users."""
    from mailapp.models import UserProfile as UP

    start_of_month = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    # ── Counts — scoped to this admin's templates / users ──
    total_templates = TemplateFile.objects.filter(
        user=request.user, is_archived=False
    ).count()

    total_merged_docs = MergedDocument.objects.filter(
        template__user=request.user
    ).count()

    merges_this_month = MergedDocument.objects.filter(
        template__user=request.user,
        created_at__gte=start_of_month
    ).count()

    # Only count users created by this admin
    total_users = User.objects.filter(
        is_active=True, is_staff=False, is_superuser=False,
        profile__created_by=request.user
    ).count()

    # ── Recent activity — scoped ──
    recent_templates = TemplateFile.objects.filter(
        user=request.user
    ).select_related('user', 'category').order_by('-uploaded_at')[:5]

    recent_merges = MergedDocument.objects.filter(
        template__user=request.user
    ).select_related('template', 'template__user', 'created_by').order_by('-created_at')[:5]

    # ── Category stats — scoped to this admin's templates ──
    category_stats = (
        TemplateFile.objects
        .filter(user=request.user)
        .values('category__name')
        .annotate(
            template_count=Count('id', distinct=True),
            merge_count=Count('merged_documents', distinct=True)
        )
        .order_by('category__name')
    )

    # ── Template usage — scoped ──
    template_usage = (
        TemplateFile.objects
        .filter(user=request.user)
        .select_related('user')
        .annotate(merge_count=Count('merged_documents'))
        .order_by('-merge_count')
    )

    most_used_template  = template_usage.first()
    least_used_template = template_usage.last()

    # ── Field usage — scoped to this admin's templates ──
    field_usage = (
        MergedField.objects
        .filter(merged_doc__template__user=request.user)
        .values('name')
        .annotate(usage_count=Count('id'))
        .order_by('-usage_count')
    )

    most_common_field = field_usage.first()

    templates_with_most_fields = (
        TemplateFile.objects
        .filter(user=request.user)
        .select_related('user')
        .annotate(field_count=Count('fields'))
        .order_by('-field_count')[:5]
    )

    # ── User stats — scoped to users created by this admin ──
    all_public_count = TemplateFile.objects.filter(
        user=request.user, assigned_to_all=True
    ).count()

    assigned_counts = (
        GroupTemplateAssignment.objects
        .filter(template__user=request.user)
        .values('group_id')
        .annotate(individual_count=Count('id', distinct=True))
    )
    group_count_map = {row['group_id']: row['individual_count'] for row in assigned_counts}

    raw_users = (
        User.objects
        .filter(is_active=True, is_staff=False, profile__created_by=request.user)
        .annotate(merge_count=Count('created_merges', distinct=True))
        .order_by('-merge_count')
    )

    user_stats = []
    for u in raw_users:
        try:
            group_id = UP.objects.get(user=u).groups.values_list('id', flat=True).first()
            individual = group_count_map.get(group_id, 0) if group_id else 0
        except UP.DoesNotExist:
            individual = 0
        u.template_count = individual + all_public_count
        user_stats.append(u)

    # Email history overview 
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


# GROUP MANAGEMENT VIEWS

@login_required
def manage_groups(request):
    """
    Admin: full list of all groups with edit/delete controls.
    User:  only groups that contain at least one template assigned to them;
           each template in the group is flagged as accessible or blocked.
    """
    if request.user.is_staff:
        all_groups = (
            TemplateGroup.objects
            .filter(created_by=request.user)
            .prefetch_related('members__template')
            .order_by('name')
        )
        groups = []
        for group in all_groups:
            members = list(group.members.all())
            for m in members:
                m.user_has_access = True
            group.annotated_members = members
            groups.append(group)
    else:
        # Collect IDs of templates accessible to this user via their group
        from django.db.models import Q
        from mailapp.models import UserProfile as _UP5
        try:
            _admin5 = _UP5.objects.get(user=request.user).created_by
            _public_ids = set(
                TemplateFile.objects.filter(user=_admin5, assigned_to_all=True, is_archived=False)
                .values_list('id', flat=True)
            )
        except _UP5.DoesNotExist:
            _public_ids = set()
        accessible_ids = get_user_accessible_template_ids(request.user) | _public_ids

        all_groups = (
            TemplateGroup.objects
            .prefetch_related('members__template')
            .order_by('name')
        )

        groups = []
        for group in all_groups:
            members = list(group.members.all())
            for m in members:
                m.user_has_access = m.template_id in accessible_ids
            # Show group only if at least one member is accessible to this user
            if any(m.user_has_access for m in members):
                group.annotated_members = members
                groups.append(group)

    return render(request, 'manage_groups.html', {
        'groups': groups,
    })


@login_required
def delete_group(request, group_id):
    """Admin only — delete an entire group (members unlinked, templates kept)."""
    if not request.user.is_staff:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied
    group = get_object_or_404(TemplateGroup, id=group_id, created_by=request.user)
    if request.method == 'POST':
        group_name = group.name
        group.delete()
        messages.success(request, f"Group '{group_name}' deleted successfully.")
    return redirect('manage_groups')


@login_required
def remove_template_from_group(request, group_id, template_id):
    """Admin only — remove one template (step) from a group."""
    if not request.user.is_staff:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied
    group = get_object_or_404(TemplateGroup, id=group_id, created_by=request.user)
    if request.method == 'POST':
        member = get_object_or_404(TemplateGroupMember, group=group, template_id=template_id)
        template_name = member.template.name
        member.delete()
        messages.success(request, f"'{template_name}' removed from group '{group.name}'.")
    return redirect('manage_groups')


@login_required
def rename_group(request, group_id):
    """Admin only — rename a group via POST."""
    if not request.user.is_staff:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied
    group = get_object_or_404(TemplateGroup, id=group_id, created_by=request.user)
    if request.method == 'POST':
        new_name = request.POST.get('name', '').strip()
        if new_name:
            group.name = new_name
            group.save(update_fields=['name'])
            messages.success(request, f"Group renamed to '{new_name}'.")
        else:
            messages.error(request, "Group name cannot be empty.")
    return redirect('manage_groups')

# -----------------------------------------------------------------------
# Archive / Unarchive / Bulk Actions
# -----------------------------------------------------------------------

@login_required
def bulk_template_action(request):
    """
    POST-only endpoint for bulk archive, unarchive, and delete actions.
    Archive/unarchive restricted to admin (is_staff) only.
    Bulk delete also admin only.
    """
    if not request.user.is_staff:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied

    if request.method != 'POST':
        return redirect('existing_template')

    action = request.POST.get('action', '').strip()
    template_ids_raw = request.POST.getlist('template_ids')

    try:
        template_ids = [int(tid) for tid in template_ids_raw if str(tid).isdigit()]
    except (ValueError, TypeError):
        messages.error(request, "Invalid template selection.")
        return redirect('existing_template')

    if not template_ids:
        messages.error(request, "No templates selected.")
        return_url = 'archived_templates' if action == 'unarchive' else 'existing_template'
        return redirect(return_url)

    # Scope to this admin's templates only
    templates_qs = TemplateFile.objects.filter(id__in=template_ids, user=request.user)

    if action == 'archive':
        count = templates_qs.filter(is_archived=False).update(is_archived=True)
        messages.success(request, f"{count} template(s) archived successfully.")
        return redirect('existing_template')

    elif action == 'unarchive':
        count = templates_qs.filter(is_archived=True).update(is_archived=False)
        messages.success(request, f"{count} template(s) unarchived successfully.")
        return redirect('archived_templates')

    elif action == 'delete':
        names = list(templates_qs.values_list('name', flat=True))
        deleted_count = 0
        for template in templates_qs:
            template.delete()
            deleted_count += 1
        messages.success(request, f"{deleted_count} template(s) deleted permanently.")
        return redirect('existing_template')

    else:
        messages.error(request, "Unknown action.")
        return redirect('existing_template')


@login_required
def archived_templates(request):
    """
    Shows archived templates.

    Admin  : sees all their own archived templates; can manage (unarchive/delete).
    Regular user: sees only archived templates assigned to them via group or
                  individually, OR marked assigned_to_all.
                  They can perform merges but have NO manage permissions
                  (no unarchive, no delete, no bulk actions).
    """
    from django.db.models import Q

    if request.user.is_staff:
        templates = TemplateFile.objects.filter(
            user=request.user, is_archived=True
        ).select_related('category')
        categories = Category.objects.filter(user=request.user)
    else:
        # Collect all template IDs the user can access:
        # 1. Via their group(s) — GroupTemplateAssignment
        group_ids = get_user_accessible_template_ids(request.user)
        # 2. Via direct individual assignment — TemplateAssignment
        individual_ids = set(
            TemplateAssignment.objects.filter(user=request.user)
            .values_list('template_id', flat=True)
        )
        all_accessible_ids = group_ids | individual_ids
        # 3. assigned_to_all — only from the admin who created this user
        from mailapp.models import UserProfile as _UP
        try:
            _admin = _UP.objects.get(user=request.user).created_by
            _admin_q = Q(user=_admin, assigned_to_all=True)
        except _UP.DoesNotExist:
            _admin_q = Q(pk__in=[])

        # Show only archived templates they are assigned to (or this admin's public ones)
        templates = TemplateFile.objects.filter(
            Q(id__in=all_accessible_ids) | _admin_q,
            is_archived=True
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

    return render(request, "archived_templates.html", {
        "templates": templates,
        "categories": categories,
    })