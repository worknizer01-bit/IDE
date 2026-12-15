import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from .excel_processor import process_excel
from .word_processor import process_word
from .powerpoint_processor import process_powerpoint
from .pdf_processor import process_pdf
from .text_processor import process_text_file, TEXT_EXTENSIONS

PROCESSORS = {
    ".xlsx": process_excel,
    ".xlsm": process_excel,
    ".docx": process_word,
    ".pptx": process_powerpoint,
    ".pdf": process_pdf,
}
SUPPORTED_EXTENSIONS = set(PROCESSORS) | TEXT_EXTENSIONS
REVIEW_CATEGORIES = {"complex_secret_candidate_review", "private_key_header", "fuzzy_credential_label_review"}


def scan_folder(input_dir, output_dir, report_dir, progress_callback=None):
    """Recursively scan supported files and report progress from the worker thread."""
    input_dir = Path(input_dir).resolve()
    output_dir = Path(output_dir).resolve()
    report_dir = Path(report_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    sources = []
    for source in input_dir.rglob("*"):
        if not source.is_file() or source.name.startswith("~$"):
            continue
        if source.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        # Never rescan generated output if the user accidentally nests it.
        if output_dir == source or output_dir in source.parents:
            continue
        sources.append(source)

    total_files = len(sources)
    rows = []
    processed = failed = 0

    for index, source in enumerate(sources):
        relative = source.relative_to(input_dir)
        if progress_callback:
            progress_callback(index, total_files, str(relative), "processing")
        destination = output_dir / relative
        try:
            extension = source.suffix.lower()
            processor = PROCESSORS.get(extension)
            findings = processor(source, destination) if processor else process_text_file(source, destination)
            processed += 1
            if findings:
                for item in findings:
                    categories = item["categories"]
                    review = bool(REVIEW_CATEGORIES.intersection(categories))
                    candidates = item.get("candidates", [])
                    if candidates and isinstance(candidates[0], dict):
                        candidate_items = candidates
                    else:
                        candidate_items = [{
                            "candidate": item.get("candidate_credential", ""),
                            "start": None, "end": None,
                        }]
                    for candidate in candidate_items:
                        exact_location = item.get("candidate_location") or item["location"]
                        if candidate.get("start") is not None:
                            exact_location = f"{item['location']} characters {candidate['start'] + 1}-{candidate['end']}"
                        rows.append({
                            "file": str(relative),
                            "location": item["location"],
                            "candidate_location": exact_location,
                            "candidate_credential": candidate.get("candidate", ""),
                            "categories": "; ".join(categories),
                            "status": "REVIEW_REQUIRED" if review else "REDACTED",
                        })
            else:
                rows.append({
                    "file": str(relative), "location": "", "candidate_location": "",
                    "candidate_credential": "", "categories": "",
                    "status": "NO_PATTERN_MATCH",
                })
            state = "completed"
        except Exception as exc:
            failed += 1
            rows.append({
                "file": str(relative), "location": "", "candidate_location": "",
                "candidate_credential": "", "categories": "",
                "status": f"UNSCANNED_ERROR: {type(exc).__name__}",
            })
            state = "failed"
        if progress_callback:
            progress_callback(index + 1, total_files, str(relative), state)

    report_path = report_dir / "security_audit_report.csv"
    with report_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=["file", "location", "candidate_location", "candidate_credential", "categories", "status"])
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "timestamp": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "source": str(input_dir), "output": str(output_dir), "report": str(report_path),
        "total_files": total_files, "processed": processed, "failed": failed,
        "findings": sum(1 for row in rows if row["status"] in {"REDACTED", "REVIEW_REQUIRED"}),
        "review_required": sum(1 for row in rows if row["status"] == "REVIEW_REQUIRED"),
        "rows": rows,
    }
    history_path = report_dir / "scan_history.json"
    history = []
    if history_path.exists():
        try:
            history = json.loads(history_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            history = []
    history.insert(0, {key: value for key, value in summary.items() if key != "rows"})
    history_path.write_text(json.dumps(history[:50], indent=2), encoding="utf-8")
    return summary
