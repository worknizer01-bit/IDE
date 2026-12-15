from pathlib import Path
from openpyxl import load_workbook
from .credential_scanner import sanitize_text

def process_excel(source: Path, destination: Path):
    workbook = load_workbook(source, keep_vba=source.suffix.lower() == ".xlsm")
    findings = []
    for sheet in workbook.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if isinstance(cell.value, str):
                    cleaned, categories = sanitize_text(cell.value)
                    if categories:
                        findings.append({"location": f"{sheet.title}!{cell.coordinate}", "categories": categories})
                        cell.value = cleaned
                if cell.comment and cell.comment.text:
                    cleaned, categories = sanitize_text(cell.comment.text)
                    if categories:
                        findings.append({"location": f"{sheet.title}!{cell.coordinate} comment", "categories": categories})
                        cell.comment.text = cleaned
    destination.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(destination)
    return findings
