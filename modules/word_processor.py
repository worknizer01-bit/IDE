import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from docx import Document
from .credential_scanner import sanitize_text, find_candidates


def _process_paragraph(paragraph, location, findings):
    original = paragraph.text
    cleaned, categories = sanitize_text(original)
    if not categories:
        return
    candidates = find_candidates(original)
    findings.append({
        "location": location,
        "categories": categories,
        "candidates": candidates,
    })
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


def _scan_xml_word_package(source, destination):
    """Recover malformed/producer-specific DOCX packages without python-docx."""
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    text_tag = "{%s}t" % ns["w"]
    findings = []
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source, "r") as zin, zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename.startswith("word/") and info.filename.endswith(".xml"):
                try:
                    root = ET.fromstring(data)
                    for pi, paragraph in enumerate(root.findall(".//w:p", ns), 1):
                        text_nodes = paragraph.findall(".//w:t", ns)
                        original = "".join(node.text or "" for node in text_nodes)
                        cleaned, categories = sanitize_text(original)
                        if categories:
                            candidates = find_candidates(original)
                            findings.append({
                                "location": f"{info.filename} paragraph {pi}",
                                "categories": categories,
                                "candidates": candidates,
                            })
                            if text_nodes:
                                text_nodes[0].text = cleaned
                                for node in text_nodes[1:]:
                                    node.text = ""
                    data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
                except ET.ParseError:
                    # Preserve unparseable package parts; this fallback is not a full DOCX repair tool.
                    pass
            zout.writestr(info, data)
    if not findings and not zipfile.is_zipfile(destination):
        raise ValueError("Invalid Word package")
    return findings


def _scan_legacy_with_converter(source, destination):
    """Convert genuine legacy Word documents locally when an installed converter is available."""
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if office:
        with tempfile.TemporaryDirectory() as temp:
            converted = subprocess.run(
                [office, "--headless", "--convert-to", "docx", "--outdir", temp, str(source)],
                capture_output=True, text=True, timeout=120,
            )
            converted_path = Path(temp) / (source.stem + ".docx")
            if converted.returncode == 0 and converted_path.is_file():
                return _scan_xml_word_package(converted_path, destination)

    # Optional Microsoft Word COM fallback (Windows + locally installed Word).
    if __import__("sys").platform == "win32":
        try:
            import win32com.client
            with tempfile.TemporaryDirectory() as temp:
                converted_path = Path(temp) / (source.stem + "_converted.docx")
                word = win32com.client.DispatchEx("Word.Application")
                word.Visible = False
                word.DisplayAlerts = 0
                try:
                    doc = word.Documents.Open(str(source.resolve()), ReadOnly=True, AddToRecentFiles=False)
                    try:
                        doc.SaveAs2(str(converted_path), FileFormat=16)
                    finally:
                        doc.Close(False)
                finally:
                    word.Quit()
                if converted_path.is_file():
                    return _scan_xml_word_package(converted_path, destination)
        except Exception as exc:
            raise ValueError(f"Legacy Word conversion failed: {type(exc).__name__}") from exc

    raise ValueError(
        "File is not a valid DOCX package. To scan legacy DOC content, install/use LibreOffice or Microsoft Word locally."
    )


def process_word(source: Path, destination: Path):
    findings = []
    try:
        document = Document(source)
    except KeyError:
        # Some third-party DOCX generators produce package relationships that
        # python-docx cannot resolve; recover text directly from Word XML.
        return _scan_xml_word_package(source, destination)
    except (zipfile.BadZipFile, OSError):
        if zipfile.is_zipfile(source):
            return _scan_xml_word_package(source, destination)
        return _scan_legacy_with_converter(source, destination)

    for i, paragraph in enumerate(document.paragraphs, 1):
        _process_paragraph(paragraph, f"body paragraph {i}", findings)
    for i, table in enumerate(document.tables, 1):
        _process_table(table, f"body table {i}", findings)
    for si, section in enumerate(document.sections, 1):
        try:
            parts = [("header", section.header), ("footer", section.footer),
                     ("first-page header", section.first_page_header),
                     ("first-page footer", section.first_page_footer)]
        except KeyError:
            # Broken/missing header/footer relationships can trigger KeyError
            # after python-docx has already opened the package.
            return _scan_xml_word_package(source, destination)
        for kind, part in parts:
            for pi, paragraph in enumerate(part.paragraphs, 1):
                _process_paragraph(paragraph, f"section {si} {kind} paragraph {pi}", findings)
            for ti, table in enumerate(part.tables, 1):
                _process_table(table, f"section {si} {kind} table {ti}", findings)
    destination.parent.mkdir(parents=True, exist_ok=True)
    document.save(destination)
    return findings
