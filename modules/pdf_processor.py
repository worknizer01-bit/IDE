from pathlib import Path
import fitz
from .credential_scanner import scan_text


def process_pdf(source: Path, destination: Path):
    """Redact flagged PDF text spans. Image-only/scanned pages require OCR and are not covered."""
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
                            findings.append({
                                "location": f"page {page_number}",
                                "categories": categories,
                            })
                            rect = fitz.Rect(span["bbox"])
                            page.add_redact_annot(rect, fill=(0, 0, 0))
            page.apply_redactions()
        destination.parent.mkdir(parents=True, exist_ok=True)
        document.save(destination, garbage=4, deflate=True)
    finally:
        document.close()
    return findings
