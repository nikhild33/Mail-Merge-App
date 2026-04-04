from django.shortcuts import render
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, FileResponse
from .forms import TemplateUploadForm
from .models import TemplateFile, TemplateField, MergedDocument, MergedField, Category, TemplateAssignment
from mailapp.models import FieldPreset
from mailapp.utils import extract_placeholders, merge_docx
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

def generate_single_document(template, field_values, created_by=None):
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
        created_by=created_by,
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

            # ✅ CATEGORY HANDLING (case-insensitive)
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

            messages.success(request, f"Template '{uploaded_file.name}' uploaded successfully!")
            return redirect("existing_template")

    else:
        form = TemplateUploadForm()
    
    categories = Category.objects.filter(user=request.user)

    return render(request, "upload_template.html", {"form": form, "categories": categories})


@never_cache
@login_required
def existing_template(request):
    if request.user.is_staff:
        # Admin sees their own templates
        templates = TemplateFile.objects.filter(
            user=request.user
        ).select_related('category')
        categories = Category.objects.filter(user=request.user)
    else:
        # Regular user sees:
        # 1. Templates individually assigned to them
        # 2. Templates marked assigned_to_all=True (includes new users automatically)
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

# Main entry point for merging
# GET → show form
# POST → generate merge
@login_required
def fill_fields(request, template_id):
    """Main view - delegates to helpers"""
    if request.user.is_staff:
        template = get_object_or_404(TemplateFile, id=template_id, user=request.user)
    else:
        # Regular user can only use templates assigned to them
        assigned_ids = list(TemplateAssignment.objects.filter(
            user=request.user
        ).values_list('template_id', flat=True))
        if int(template_id) not in assigned_ids:
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied
        template = get_object_or_404(TemplateFile, id=template_id)
    
    if request.method == "POST":
        return handle_merge_request(request, template)
    
    return handle_field_form(request, template)




@login_required
def multi_merge_category(request):
    categories = Category.objects.filter(
        user=request.user,
        templates__isnull=False   # ✅ use related_name
    ).distinct().order_by('name')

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

    template_ids = (
        request.POST.getlist('templates')
        if 'generate' not in request.POST
        else request.POST.getlist('template_ids')
    )

    templates = TemplateFile.objects.filter(id__in=template_ids)

    # ==========================================================
    # STEP 1 → Show Combined Form With Merged Presets
    # ==========================================================
    if request.method == "POST" and "generate" not in request.POST:

        combined_fields = {}

        for template in templates:
            for field in template.fields.prefetch_related('presets').all():

                if field.name not in combined_fields:
                    combined_fields[field.name] = {
                        "name": field.name,
                        "presets": set()
                    }

                # Merge presets from all templates
                for preset in field.presets.all():
                    combined_fields[field.name]["presets"].add(preset.value)

        # Convert sets to sorted lists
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

    # ==========================================================
    # STEP 2 → Generate Documents Separately Per Template
    # ==========================================================
    if request.method == "POST" and "generate" in request.POST:

        # Collect all submitted values once
        field_values = {}
        all_field_names = set(
            f.name for t in templates for f in t.fields.all()
        )

        for field_name in all_field_names:
            field_values[field_name] = request.POST.get(field_name, "")

        # Generate separate document for each template
        for template in templates:

            # Only use fields belonging to THIS template
            data = {
                f.name: field_values.get(f.name, "")
                for f in template.fields.all()
            }

            merged_file_path = merge_docx(template.file.path, data)

            # Create merged document entry
            merged_doc = MergedDocument.objects.create(
                template=template,
                created_by=request.user,
                row_count=1,
                summary=str(data)
            )

            # Attach generated file
            with open(merged_file_path, 'rb') as f:
                merged_doc.file.save(
                    os.path.basename(merged_file_path),
                    File(f),
                    save=True
                )

            # Save only relevant field values
            for name, value in data.items():
                MergedField.objects.create(
                    merged_doc=merged_doc,
                    name=name,
                    value=value
                )

        return redirect('dashboard')
    

@admin_required
def overview(request):
    user = request.user

    # ================================
    # BASIC STATS
    # ================================

    total_templates = TemplateFile.objects.filter(user=user).count()

    total_merged_docs = MergedDocument.objects.filter(
        template__user=user
    ).count()

    

    start_of_month = timezone.now().replace(day=1)

    merges_this_month = MergedDocument.objects.filter(
        template__user=user,
        created_at__gte=start_of_month
    ).count()

    # ================================
    # RECENT ACTIVITY
    # ================================

    recent_templates = TemplateFile.objects.filter(
        user=user
    ).order_by('-uploaded_at')[:5]

    recent_merges = MergedDocument.objects.filter(
        template__user=user
    ).select_related('template').order_by('-created_at')[:5]

    # ================================
    # CATEGORY ANALYTICS
    # ================================

    category_stats = (
    TemplateFile.objects
    .filter(user=user)
    .values('category__name')
    .annotate(
        template_count=Count('id', distinct=True),
        merge_count=Count('merged_documents', distinct=True)
    )
    .order_by('category__name')
    )

    # ================================
    # TEMPLATE USAGE
    # ================================

    template_usage = (
        TemplateFile.objects
        .filter(user=user)
        .annotate(merge_count=Count('merged_documents'))
        .order_by('-merge_count')
    )

    most_used_template = template_usage.first()
    least_used_template = template_usage.last()

    # ================================
    # FIELD ANALYTICS
    # ================================

    field_usage = (
        MergedField.objects
        .filter(merged_doc__template__user=user)
        .values('name')
        .annotate(usage_count=Count('id'))
        .order_by('-usage_count')
    )

    most_common_field = field_usage.first()

    templates_with_most_fields = (
        TemplateFile.objects
        .filter(user=user)
        .annotate(field_count=Count('fields'))
        .order_by('-field_count')[:5]
    )

    context = {
        "total_templates": total_templates,
        "total_merged_docs": total_merged_docs,
        "merges_this_month": merges_this_month,

        "recent_templates": recent_templates,
        "recent_merges": recent_merges,

        "category_stats": category_stats,

        "template_usage": template_usage,
        "most_used_template": most_used_template,
        "least_used_template": least_used_template,

        "most_common_field": most_common_field,
        "templates_with_most_fields": templates_with_most_fields,
    }

    return render(request, "overview.html", context)