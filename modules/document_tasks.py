"""Local extraction helpers for offline AI reporting."""
from pathlib import Path
from .credential_scanner import sanitize_text
import xml.etree.ElementTree as ET

SUPPORTED = {
    ".docx", ".xlsx", ".xlsm", ".pptx", ".pdf", ".xml", ".txt", ".md",
    ".csv", ".log", ".ini", ".cfg", ".json", ".yaml", ".yml",
}


def extract_file(path):
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".pdf":
        import fitz
        with fitz.open(path) as doc:
            return "\n".join(page.get_text() for page in doc)
    if ext == ".docx":
        from docx import Document
        doc = Document(path)
        parts = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            parts.extend(" | ".join(cell.text for cell in row.cells) for row in table.rows)
        for section in doc.sections:
            parts.extend(p.text for p in section.header.paragraphs)
            parts.extend(p.text for p in section.footer.paragraphs)
        return "\n".join(parts)
    if ext in {".xlsx", ".xlsm"}:
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            lines = []
            for ws in wb.worksheets:
                lines.append(f"## Sheet: {ws.title}")
                for row in ws.iter_rows(values_only=True):
                    vals = [str(v) for v in row if v is not None]
                    if vals:
                        lines.append(" | ".join(vals))
            return "\n".join(lines)
        finally:
            wb.close()
    if ext == ".pptx":
        from pptx import Presentation
        prs = Presentation(path)
        return "\n".join(
            f"Slide {i}: " + " | ".join(sh.text for sh in slide.shapes if getattr(sh, "has_text_frame", False))
            for i, slide in enumerate(prs.slides, 1)
        )
    if ext == ".xml":
        try:
            root = ET.parse(path).getroot()
            return "\n".join(f"{el.tag}: {el.text or ''}" for el in root.iter())
        except ET.ParseError:
            return path.read_text(encoding="utf-8", errors="replace")
    return path.read_text(encoding="utf-8", errors="replace")


def iter_folder_documents(folder, progress=None):
    """Yield independently extracted, secret-masked documents; never concatenate the whole tree."""
    folder = Path(folder)
    files = sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED)
    for index, path in enumerate(files, 1):
        relative = str(path.relative_to(folder))
        if progress:
            progress(index, len(files), relative)
        try:
            extracted = extract_file(path)
            masked, _ = sanitize_text(extracted)
            if masked.strip():
                yield {"path": relative, "text": masked, "error": ""}
            else:
                yield {"path": relative, "text": "", "error": "No extractable text"}
        except Exception as exc:
            yield {"path": relative, "text": "", "error": f"{type(exc).__name__}: {exc}"}


def collect_folder_text(folder, max_chars=26000, progress=None):
    """Backward-compatible bounded collector. Prefer iter_folder_documents for AI tasks."""
    chunks, used, count = [], 0, 0
    for item in iter_folder_documents(folder, progress=progress):
        count += 1
        if item["error"]:
            chunks.append(f"\n[EXTRACTION ISSUE: {item['path']}: {item['error']}]")
            continue
        remaining = max_chars - used
        if remaining <= 0:
            break
        chunk = f"\n\n===== FILE: {item['path']} =====\n{item['text'][:remaining]}\n"
        chunks.append(chunk)
        used += len(chunk)
    if not chunks:
        raise ValueError("No supported documents were found in the selected folder.")
    return "\n".join(chunks), count
