# mailapp/utils.py
from docx import Document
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


def merge_docx(template_path, replacements, output_path):
    """Replace placeholders with actual values"""
    
    if not os.path.exists(template_path):
        raise FileNotFoundError(f"Template file not found at: {template_path}")
    
    doc = Document(template_path)
    
    # Replace in paragraphs
    for paragraph in doc.paragraphs:
        for key, value in replacements.items():
            # Match both {{ key }} and {{key}}
            paragraph.text = re.sub(
                r'\{\{\s*' + re.escape(key) + r'\s*\}\}',
                value,
                paragraph.text
            )
    
    # Replace in tables
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for key, value in replacements.items():
                    cell.text = re.sub(
                        r'\{\{\s*' + re.escape(key) + r'\s*\}\}',
                        value,
                        cell.text
                    )
    
    doc.save(output_path)