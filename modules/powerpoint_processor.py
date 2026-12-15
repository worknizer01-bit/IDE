from pathlib import Path
from pptx import Presentation
from .credential_scanner import sanitize_text, find_candidates


def _record(findings, location, original, categories):
    for candidate in find_candidates(original):
        findings.append({
            "location": location,
            "candidate_location": f"{location} characters {candidate['start'] + 1}-{candidate['end']}",
            "candidate_credential": candidate["candidate"],
            "categories": categories,
        })


def process_powerpoint(source: Path, destination: Path):
    presentation = Presentation(source)
    findings = []
    for si, slide in enumerate(presentation.slides, 1):
        for shape in slide.shapes:
            location = f"slide {si} shape {shape.shape_id}"
            if shape.has_text_frame:
                for pi, paragraph in enumerate(shape.text_frame.paragraphs, 1):
                    original = paragraph.text
                    cleaned, categories = sanitize_text(original)
                    if categories:
                        _record(findings, f"{location} paragraph {pi}", original, categories)
                        if paragraph.runs:
                            paragraph.runs[0].text = cleaned
                            for run in paragraph.runs[1:]:
                                run.text = ""
                        else:
                            paragraph.text = cleaned
            if shape.has_table:
                for ri, row in enumerate(shape.table.rows, 1):
                    for ci, cell in enumerate(row.cells, 1):
                        original = cell.text
                        cleaned, categories = sanitize_text(original)
                        if categories:
                            _record(findings, f"{location} table R{ri}C{ci}", original, categories)
                            cell.text = cleaned
    destination.parent.mkdir(parents=True, exist_ok=True)
    presentation.save(destination)
    return findings
