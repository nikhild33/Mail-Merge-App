# mailapp/utils.py
from docx import Document
from django.conf import settings
import uuid
import re
import os


def extract_placeholders(file_path):
    """
    Extract unique placeholders like {{field_name}} from a .docx file
    in document order (paragraphs first, then tables).
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Template file not found at: {file_path}")

    doc = Document(file_path)
    placeholders = []
    seen = set()

    pattern = r'\{\{\s*(\w+)\s*\}\}'

    for paragraph in doc.paragraphs:
        for placeholder in re.findall(pattern, paragraph.text):
            if placeholder not in seen:
                placeholders.append(placeholder)
                seen.add(placeholder)

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for placeholder in re.findall(pattern, cell.text):
                    if placeholder not in seen:
                        placeholders.append(placeholder)
                        seen.add(placeholder)

    return placeholders


def _replace_in_paragraph(paragraph, replacements):
    """
    Replace {{placeholders}} run by run.

    Each run in Word has its own formatting (bold, italic, font size, color etc.).
    By replacing inside each run individually — without ever merging runs —
    the replacement value automatically inherits the exact formatting of the
    run that contained the placeholder.

    The only edge case this does NOT handle is a placeholder that Word has
    split across two runs (e.g. '{{na' in run1 and 'me}}' in run2). That
    is handled by the cross-run stitch below before per-run replacement.
    """
    pattern = re.compile(r'\{\{\s*\w+\s*\}\}')

    if not paragraph.runs:
        return

    # ----------------------------------------------------------------
    # Step 1: Stitch cross-run splits.
    #
    # Word sometimes splits a placeholder across multiple consecutive
    # runs, e.g.:
    #   run0: "Dear {{"   run1: "name"   run2: "}}, your ref..."
    #
    # We detect this by checking whether the full paragraph text has a
    # placeholder that no single run contains entirely. When found, we
    # carefully merge ONLY the affected consecutive runs into the first
    # of them, preserving all other runs untouched.
    # ----------------------------------------------------------------
    full_text = ''.join(r.text for r in paragraph.runs)
    if not pattern.search(full_text):
        return  # nothing to do

    # Build a list of (start_char, end_char, run_index) for quick lookup
    run_spans = []
    pos = 0
    for i, run in enumerate(paragraph.runs):
        run_spans.append((pos, pos + len(run.text), i))
        pos += len(run.text)

    # Find placeholders that span more than one run and stitch them
    for match in pattern.finditer(full_text):
        ms, me = match.start(), match.end()
        touched = [i for (rs, re_, i) in run_spans if rs < me and re_ > ms]
        if len(touched) <= 1:
            continue  # already inside a single run

        # Merge touched runs into the first one
        first_run = paragraph.runs[touched[0]]
        merged_text = ''.join(paragraph.runs[i].text for i in touched)
        first_run.text = merged_text
        for i in touched[1:]:
            paragraph.runs[i].text = ''

        # Rebuild run_spans after the merge
        run_spans = []
        p = 0
        for i, run in enumerate(paragraph.runs):
            run_spans.append((p, p + len(run.text), i))
            p += len(run.text)

    # ----------------------------------------------------------------
    # Step 2: Replace run by run.
    #
    # Each run now wholly contains any placeholder it has. We simply
    # do a regex sub inside each run's text. The run's own formatting
    # (font size, bold, italic, color, underline, font name) stays
    # completely untouched — we never touch run.font or run.bold etc.
    # ----------------------------------------------------------------
    ph_pattern = re.compile(
        r'\{\{\s*(' + '|'.join(re.escape(k) for k in replacements) + r')\s*\}\}'
    )

    for run in paragraph.runs:
        if not run.text:
            continue
        if not ph_pattern.search(run.text):
            continue
        run.text = ph_pattern.sub(lambda m: str(replacements[m.group(1)]), run.text)


def merge_docx(template_path, replacements, output_path=None):
    """
    Open a .docx template, replace all {{placeholders}} with values from
    the `replacements` dict, and save to `output_path`.

    The replaced text automatically inherits the font size, italic, bold,
    underline, font name, and color of the placeholder it replaced —
    because replacement happens inside each run without touching its
    formatting properties.

    Args:
        template_path (str): Absolute path to the .docx template file.
        replacements  (dict): e.g. {'name': 'John', 'date': '2024-01-01'}
        output_path   (str|None): Where to save the merged file.
                                  Auto-generated under MEDIA_ROOT/merged/ if None.

    Returns:
        str: Absolute path to the saved merged file.
    """
    if not os.path.exists(template_path):
        raise FileNotFoundError(f"Template file not found at: {template_path}")

    if output_path is None:
        merged_folder = os.path.join(settings.MEDIA_ROOT, "merged")
        os.makedirs(merged_folder, exist_ok=True)
        output_filename = f"merged_{uuid.uuid4()}.docx"
        output_path = os.path.join(merged_folder, output_filename)

    doc = Document(template_path)

    # Body paragraphs
    for paragraph in doc.paragraphs:
        _replace_in_paragraph(paragraph, replacements)

    # Table cells
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    _replace_in_paragraph(paragraph, replacements)

    # Headers and footers
    for section in doc.sections:
        for paragraph in section.header.paragraphs:
            _replace_in_paragraph(paragraph, replacements)
        for paragraph in section.footer.paragraphs:
            _replace_in_paragraph(paragraph, replacements)

    doc.save(output_path)
    return output_path

def get_next_output_filename(template):
    """
    Returns the next output filename for a template merge.
    Format : <output_prefix>_001.docx, _002.docx ... _999.docx, _1000.docx ...
    Fallback: merged_<template_id>_001.docx when no prefix is set.

    IMPORTANT: call this BEFORE MergedDocument.objects.create() so the count
    reflects only previously completed merges, not the one being created now.
    Zero-padded to 3 digits minimum; expands naturally beyond 999.
    """
    from template.models import MergedDocument
    # Count existing records BEFORE the new one is created
    existing = MergedDocument.objects.filter(template=template).count()
    next_num = existing + 1
    # Zero-pad to 3 digits min; auto-expands: 001 ... 999 -> 1000 -> 1001 ...
    padded = f"{next_num:03d}"
    prefix = template.output_prefix.strip() if getattr(template, 'output_prefix', '') else None
    if prefix:
        return f"{prefix}_{padded}.docx"
    return f"merged_{template.id}_{padded}.docx"


def format_date_fields(field_values):
    """
    Convert any YYYY-MM-DD values (submitted by <input type=\"date\">) to
    DD/MM/YYYY for display inside merged documents.

    Only transforms values that match the ISO date pattern exactly —
    all other values are passed through unchanged.
    """
    import re as _re
    _iso = _re.compile(r'^(\d{4})-(\d{2})-(\d{2})$')
    result = {}
    for key, val in field_values.items():
        m = _iso.match(str(val).strip()) if val else None
        if m:
            result[key] = f"{m.group(3)}/{m.group(2)}/{m.group(1)}"
        else:
            result[key] = val
    return result


def generate_single_document(template, field_values, created_by=None):
    """
    Single canonical function to generate one merged document.
    Used by both mailapp/views.py and template/views.py.

    - Extracts placeholders from the template
    - Merges field values into the docx
    - Creates MergedDocument + MergedField records in DB
    - Saves file with custom prefix + auto-increment filename
    - Returns a FileResponse for immediate download
    """
    import tempfile
    from django.http import FileResponse
    from django.core.files.base import ContentFile
    from template.models import MergedDocument, MergedField

    # Map submitted values to placeholders
    placeholders = extract_placeholders(template.file.path)
    field_values_clean = {p: field_values.get(p, "") for p in placeholders}
    # Convert YYYY-MM-DD → DD/MM/YYYY for all date fields before merging
    field_values_clean = format_date_fields(field_values_clean)

    # Merge into a temp file
    output_path = tempfile.mktemp(prefix="merged_single_", suffix=".docx")
    merge_docx(template.file.path, field_values_clean, output_path)

    # Compute filename BEFORE creating the DB record so count is correct
    output_filename = get_next_output_filename(template)

    # Save DB record
    summary = " | ".join(list(field_values_clean.values())[:3])
    merged_doc = MergedDocument.objects.create(
        template=template,
        created_by=created_by,
        row_count=1,
        summary=summary
    )

    # Save field values (raw placeholder names — no title/replace)
    for name, value in field_values_clean.items():
        MergedField.objects.create(
            merged_doc=merged_doc,
            name=name,
            value=value
        )

    # Attach file to DB record
    with open(output_path, "rb") as f:
        merged_doc.file.save(output_filename, ContentFile(f.read()), save=True)

    # Return as download
    return FileResponse(
        open(output_path, "rb"),
        as_attachment=True,
        filename=output_filename
    )

# ── Group-based template access helpers ────────────────────────────────────────

def get_user_accessible_template_ids(user):
    """Return a set of template IDs accessible to a regular user via their groups."""
    from mailapp.models import UserProfile
    from template.models import GroupTemplateAssignment
    try:
        profile = user.profile
        group_ids = list(profile.groups.values_list('id', flat=True))
        if group_ids:
            return set(
                GroupTemplateAssignment.objects.filter(group_id__in=group_ids)
                .values_list('template_id', flat=True)
            )
    except UserProfile.DoesNotExist:
        pass
    return set()


def user_can_access_template(user, template):
    """Check if a regular user can access a template (via group or assigned_to_all)."""
    if template.assigned_to_all:
        return True
    return template.id in get_user_accessible_template_ids(user)