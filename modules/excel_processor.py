from pathlib import Path
from openpyxl import load_workbook
from .credential_scanner import sanitize_text, find_candidates


def _record(findings, location, original, categories):
    for candidate in find_candidates(original):
        findings.append({
            "location": location,
            "candidate_location": f"{location} characters {candidate['start'] + 1}-{candidate['end']}",
            "candidate_credential": candidate["candidate"],
            "categories": categories,
        })


def process_excel(source: Path, destination: Path):
    workbook = load_workbook(source, keep_vba=source.suffix.lower() == ".xlsm")
    findings = []
    for sheet in workbook.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if isinstance(cell.value, str):
                    original = cell.value
                    cleaned, categories = sanitize_text(original)
                    if categories:
                        _record(findings, f"{sheet.title}!{cell.coordinate}", original, categories)
                        cell.value = cleaned
                if cell.comment and cell.comment.text:
                    original = cell.comment.text
                    cleaned, categories = sanitize_text(original)
                    if categories:
                        _record(findings, f"{sheet.title}!{cell.coordinate} comment", original, categories)
                        cell.comment.text = cleaned
    destination.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(destination)
    return findings
