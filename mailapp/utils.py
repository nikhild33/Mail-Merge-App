# mailapp/utils.py
from docx import Document
from django.conf import settings
import uuid
import re
import os

def extract_placeholders(file_path):
    """Extract placeholders like {{field_name}} from docx in document order"""
    
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Template file not found at: {file_path}")
    
    doc = Document(file_path)
    placeholders = []
    seen = set()
    
    # Updated regex to allow spaces: {{ name }} or {{name}}
    pattern = r'\{\{\s*(\w+)\s*\}\}'
    
    # Search in paragraphs
    for paragraph in doc.paragraphs:
        found = re.findall(pattern, paragraph.text)
        for placeholder in found:
            if placeholder not in seen:
                placeholders.append(placeholder)
                seen.add(placeholder)
    
    # Search in tables
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                found = re.findall(pattern, cell.text)
                for placeholder in found:
                    if placeholder not in seen:
                        placeholders.append(placeholder)
                        seen.add(placeholder)
    
    return placeholders


def merge_docx(template_path, replacements, output_path=None):
    import os, uuid, re
    from docx import Document
    from django.conf import settings

    if not os.path.exists(template_path):
        raise FileNotFoundError(f"Template file not found at: {template_path}")

    # If no output_path is provided, generate one
    if output_path is None:
        merged_folder = os.path.join(settings.MEDIA_ROOT, "merged")
        os.makedirs(merged_folder, exist_ok=True)
        output_filename = f"merged_{uuid.uuid4()}.docx"
        output_path = os.path.join(merged_folder, output_filename)

    doc = Document(template_path)

    # Helper function to replace text
    def replace_text(text):
        for key, value in replacements.items():
            text = re.sub(r'\{\{\s*' + re.escape(key) + r'\s*\}\}', str(value), text)
        return text

    # Replace in paragraphs
    for paragraph in doc.paragraphs:
        paragraph.text = replace_text(paragraph.text)

    # Replace in tables
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                cell.text = replace_text(cell.text)

    # Replace in headers and footers
    for section in doc.sections:
        for paragraph in section.header.paragraphs:
            paragraph.text = replace_text(paragraph.text)
        for paragraph in section.footer.paragraphs:
            paragraph.text = replace_text(paragraph.text)

    doc.save(output_path)
    return output_path