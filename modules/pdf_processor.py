from pathlib import Path
import fitz
from .credential_scanner import scan_text, find_candidates


def process_pdf(source: Path, destination: Path):
    """Redact flagged PDF text spans and report candidate text/character positions."""
    findings = []
    document = fitz.open(source)
    try:
        for page_number, page in enumerate(document, 1):
            data = page.get_text("dict")
            for block in data.get("blocks", []):
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = span.get("text", "")
                        categories = scan_text(text)
                        if categories:
                            rect = fitz.Rect(span["bbox"])
                            for candidate in find_candidates(text):
                                findings.append({
                                    "location": f"page {page_number}",
                                    "candidate_location": f"page {page_number}, characters {candidate['start'] + 1}-{candidate['end']}",
                                    "candidate_credential": candidate["candidate"],
                                    "categories": categories,
                                })
                            page.add_redact_annot(rect, fill=(0, 0, 0))
            page.apply_redactions()
        destination.parent.mkdir(parents=True, exist_ok=True)
        document.save(destination, garbage=4, deflate=True)
    finally:
        document.close()
    return findings
