# mailapp/utils.py
from docx import Document
from django.conf import settings
from copy import deepcopy
from lxml import etree
import uuid
import re
import os

W   = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
XML = 'http://www.w3.org/XML/1998/namespace'


# ---------------------------------------------------------------------------
# extract_placeholders
# ---------------------------------------------------------------------------

def extract_placeholders(file_path):
    """
    Extract unique placeholders like {{field_name}} or {{ field_name }}
    from a .docx file in document order (paragraphs first, then tables).
    Spaces inside the braces are ignored.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Template file not found at: {file_path}")

    doc = Document(file_path)
    placeholders = []
    seen = set()
    pattern = r'\{\{\s*(\w+)\s*\}\}'

    for paragraph in doc.paragraphs:
        for ph in re.findall(pattern, paragraph.text):
            if ph not in seen:
                placeholders.append(ph)
                seen.add(ph)

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for ph in re.findall(pattern, cell.text):
                    if ph not in seen:
                        placeholders.append(ph)
                        seen.add(ph)

    return placeholders


# ---------------------------------------------------------------------------
# Internal XML helpers
# ---------------------------------------------------------------------------

def _has_formatting(r_elem):
    """
    Return True if this <w:r> element has any explicit formatting.
    Any child element inside <w:rPr> counts — bold, italic, font size,
    color, underline, etc.
    """
    rpr = r_elem.find(f'{{{W}}}rPr')
    if rpr is None:
        return False
    return len(rpr) > 0


def _set_r_text(r_elem, text):
    """Set text on a raw <w:r> XML element, preserving spaces correctly."""
    t = r_elem.find(f'{{{W}}}t')
    if t is None:
        t = etree.SubElement(r_elem, f'{{{W}}}t')
    t.text = text
    if text != text.strip():
        t.set(f'{{{XML}}}space', 'preserve')
    else:
        t.attrib.pop(f'{{{XML}}}space', None)


def _get_r_text(r_elem):
    """Get text from a raw <w:r> XML element."""
    t = r_elem.find(f'{{{W}}}t')
    return t.text if t is not None and t.text else ''


def _find_fmt_run(r_elems, touched, ph_key):
    """
    Find the best run to copy formatting from, handling all 4 styling cases:

    Case 1 — whole placeholder styled:   {{ name }}  ← entire thing italic
             keyword run has formatting → pick it (Priority 1)

    Case 2 — only keyword styled:        {{ name }}  ← only 'name' italic
             keyword run has formatting → pick it (Priority 1)

    Case 3 — no styling at all:          {{ name }}  ← nothing styled
             no run has formatting → fall back to keyword run (Priority 3)

    Case 4 — only {{ or }} styled:       {{ name }}  ← only '{{' italic
             keyword run has NO formatting, but '{{' run does → pick it (Priority 2)

    Priority order:
        1. Run containing the keyword AND has formatting   (Cases 1 & 2)
        2. Any touched run that has formatting             (Case 4)
        3. Run containing the keyword, even if unstyled   (Case 3)
        4. First touched run                              (last resort)
    """
    # Priority 1: keyword run with formatting
    for idx in touched:
        if ph_key in _get_r_text(r_elems[idx]) and _has_formatting(r_elems[idx]):
            return idx

    # Priority 2: any touched run with formatting (catches Case 4)
    for idx in touched:
        if _has_formatting(r_elems[idx]):
            return idx

    # Priority 3: keyword run without formatting
    for idx in touched:
        if ph_key in _get_r_text(r_elems[idx]):
            return idx

    # Priority 4: fallback
    return touched[0]


# ---------------------------------------------------------------------------
# Core replacement logic
# ---------------------------------------------------------------------------

def _replace_in_paragraph(paragraph, replacements):
    """
    Replace {{placeholders}} in a paragraph while preserving the exact
    formatting of each placeholder, regardless of how the user styled it.

    HOW WORD STORES STYLED PLACEHOLDERS:
    When a user styles part of a placeholder in Word, it gets split into
    separate runs. For example, making only 'name' italic in '{{ name }}'
    produces 3 runs internally:

        run[0]: "Dear {{ "   → normal
        run[1]: "name"       → italic   ← the styled part
        run[2]: " }},"       → normal

    THE FIX — work directly on <w:r> XML elements:
        1. Reconstruct the full paragraph text to detect placeholders.
        2. For each placeholder that spans multiple runs, find the best
           run to copy formatting from using _find_fmt_run() (handles
           all 4 styling cases).
        3. Replace the touched runs with exactly 3 new runs:
               prefix_r  → text before {{, original surrounding formatting
               value_r   → replacement value, inherits placeholder's formatting
               suffix_r  → text after }},  original surrounding formatting
        4. For single-run placeholders, do a simple text replace in place.

    Processing matches in REVERSE order ensures character positions of
    earlier matches stay valid when we modify the XML for later matches.
    """
    if not paragraph.runs:
        return

    full_text = ''.join(r.text for r in paragraph.runs)
    ph_check  = re.compile(r'\{\{\s*\w+\s*\}\}')
    if not ph_check.search(full_text):
        return

    r_tag  = f'{{{W}}}r'
    p_elem = paragraph._p

    def get_r_elems():
        return [c for c in p_elem if c.tag == r_tag]

    def build_spans(r_elems):
        spans, pos = [], 0
        for i, r in enumerate(r_elems):
            t = _get_r_text(r)
            spans.append((pos, pos + len(t), i))
            pos += len(t)
        return spans

    matches = list(ph_check.finditer(full_text))

    for match in reversed(matches):
        ms, me  = match.start(), match.end()
        ph_key  = re.search(r'\w+', match.group(0)).group(0)
        value   = str(replacements.get(ph_key, match.group(0)))

        r_elems = get_r_elems()
        spans   = build_spans(r_elems)
        touched = [i for (rs, re_, i) in spans if rs < me and re_ > ms]

        if not touched:
            continue

        if len(touched) == 1:
            # Whole placeholder is in one run — simple replace, formatting untouched
            r   = r_elems[touched[0]]
            old = _get_r_text(r)
            new = re.sub(r'\{\{\s*' + re.escape(ph_key) + r'\s*\}\}', value, old)
            _set_r_text(r, new)
            continue

        # Cross-run split — find the run with the best formatting to copy
        fmt_idx  = _find_fmt_run(r_elems, touched, ph_key)

        first_rs = spans[touched[0]][0]
        last_re  = spans[touched[-1]][1]
        prefix   = full_text[first_rs:ms]   # text before {{
        suffix   = full_text[me:last_re]     # text after }}

        # Build 3 precise replacement runs
        prefix_r = deepcopy(r_elems[touched[0]])   # keeps surrounding text style
        _set_r_text(prefix_r, prefix)

        value_r  = deepcopy(r_elems[fmt_idx])       # keeps placeholder style
        _set_r_text(value_r, value)

        suffix_r = deepcopy(r_elems[touched[-1]])   # keeps surrounding text style
        _set_r_text(suffix_r, suffix)

        # Remove all touched runs, insert our 3 precise runs in their place
        parent     = r_elems[touched[0]].getparent()
        insert_pos = list(parent).index(r_elems[touched[0]])
        for idx in touched:
            parent.remove(r_elems[idx])

        parent.insert(insert_pos,     prefix_r)
        parent.insert(insert_pos + 1, value_r)
        parent.insert(insert_pos + 2, suffix_r)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def merge_docx(template_path, replacements, output_path=None):
    """
    Open a .docx template, replace all {{placeholders}} with values from
    the `replacements` dict, and save to `output_path`.

    Handles all 4 ways a user might style a placeholder in Word:

        Case 1 — whole placeholder styled:  {{ name }}  (entire thing italic)
        Case 2 — only keyword styled:       {{ name }}  (only 'name' italic)
        Case 3 — no styling at all:         {{ name }}  (plain text)
        Case 4 — only {{ or }} styled:      {{ name }}  (only '{{' italic)

    In every case, only the replacement VALUE gets the styling — the
    surrounding text (e.g. "Dear " and ",") stays exactly as it was.

    Also supports:
        - {{name}}, {{ name }}, {{  name  }}  (any spaces inside braces)
        - Bold, italic, font size, color, underline, font name
        - Body paragraphs, tables, headers, and footers

    Args:
        template_path (str):  Absolute path to the .docx template file.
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