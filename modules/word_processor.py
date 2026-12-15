from pathlib import Path
from docx import Document
from .credential_scanner import sanitize_text

def _process_paragraph(paragraph, location, findings):
    cleaned, categories = sanitize_text(paragraph.text)
    if not categories:
        return
    findings.append({"location": location, "categories": categories})
    if paragraph.runs:
        paragraph.runs[0].text = cleaned
        for run in paragraph.runs[1:]:
            run.text = ""
    else:
        paragraph.add_run(cleaned)

def _process_table(table, prefix, findings):
    for ri, row in enumerate(table.rows, 1):
        for ci, cell in enumerate(row.cells, 1):
            loc = f"{prefix} R{ri}C{ci}"
            for pi, paragraph in enumerate(cell.paragraphs, 1):
                _process_paragraph(paragraph, f"{loc} paragraph {pi}", findings)
            for ti, nested in enumerate(cell.tables, 1):
                _process_table(nested, f"{loc} nested table {ti}", findings)

def process_word(source: Path, destination: Path):
    document = Document(source)
    findings = []
    for i, paragraph in enumerate(document.paragraphs, 1):
        _process_paragraph(paragraph, f"body paragraph {i}", findings)
    for i, table in enumerate(document.tables, 1):
        _process_table(table, f"body table {i}", findings)
    for si, section in enumerate(document.sections, 1):
        parts = [("header", section.header), ("footer", section.footer),
                 ("first-page header", section.first_page_header),
                 ("first-page footer", section.first_page_footer)]
        for kind, part in parts:
            for pi, paragraph in enumerate(part.paragraphs, 1):
                _process_paragraph(paragraph, f"section {si} {kind} paragraph {pi}", findings)
            for ti, table in enumerate(part.tables, 1):
                _process_table(table, f"section {si} {kind} table {ti}", findings)
    destination.parent.mkdir(parents=True, exist_ok=True)
    document.save(destination)
    return findings
