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
    ".xlsx": process_excel, ".xlsm": process_excel, ".docx": process_word,
    ".pptx": process_powerpoint, ".pdf": process_pdf,
}
SUPPORTED_EXTENSIONS = set(PROCESSORS) | TEXT_EXTENSIONS
REVIEW_CATEGORIES = {"complex_secret_candidate_review", "private_key_header", "fuzzy_credential_label_review"}


def scan_folder(input_dir, output_dir, report_dir, progress_callback=None, ai_reviewer=None):
    """Recursively scan supported files, then optionally run a local AI reasoning pass."""
    input_dir, output_dir, report_dir = Path(input_dir).resolve(), Path(output_dir).resolve(), Path(report_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    sources = [p for p in input_dir.rglob("*") if p.is_file() and not p.name.startswith("~$")
               and p.suffix.lower() in SUPPORTED_EXTENSIONS and output_dir not in p.parents]
    total_files, rows = len(sources), []
    processed = failed = 0
    for index, source in enumerate(sources):
        relative = source.relative_to(input_dir)
        if progress_callback: progress_callback(index, total_files, str(relative), "processing")
        destination = output_dir / relative
        try:
            processor = PROCESSORS.get(source.suffix.lower())
            findings = processor(source, destination) if processor else process_text_file(source, destination)
            processed += 1
            if findings:
                for item in findings:
                    categories = item["categories"]
                    candidates = item.get("candidates", [])
                    if not candidates:
                        candidates = [{"candidate": item.get("candidate_credential", ""), "start": None, "end": None}]
                    for candidate in candidates:
                        location = item.get("candidate_location") or item["location"]
                        if candidate.get("start") is not None:
                            location = f"{item['location']} characters {candidate['start'] + 1}-{candidate['end']}"
                        rows.append({"file": str(relative), "location": item["location"],
                            "candidate_location": location, "candidate_credential": candidate.get("candidate", ""),
                            "categories": "; ".join(categories),
                            "status": "REVIEW_REQUIRED" if REVIEW_CATEGORIES.intersection(categories) else "REDACTED",
                            "accuracy_score": "", "ai_reasoning": "", "ai_recommendation": "", "ai_decision": "Not reviewed"})
            else:
                rows.append({"file": str(relative), "location": "", "candidate_location": "",
                    "candidate_credential": "", "categories": "", "status": "NO_PATTERN_MATCH",
                    "accuracy_score": "", "ai_reasoning": "", "ai_recommendation": "", "ai_decision": "Not applicable"})
            state = "completed"
        except Exception as exc:
            failed += 1
            rows.append({"file": str(relative), "location": "", "candidate_location": "",
                "candidate_credential": "", "categories": "", "status": f"UNSCANNED_ERROR: {type(exc).__name__}",
                "accuracy_score": "", "ai_reasoning": "", "ai_recommendation": "", "ai_decision": "Not reviewed"})
            state = "failed"
        if progress_callback: progress_callback(index + 1, total_files, str(relative), state)

    ai_reviewed = False
    if ai_reviewer and any(r["status"] in {"REDACTED", "REVIEW_REQUIRED"} for r in rows):
        if progress_callback: progress_callback(total_files, total_files, "AI reasoning on scan findings", "processing")
        rows = ai_reviewer(rows)
        ai_reviewed = True

    fields = ["file", "location", "candidate_location", "candidate_credential", "categories", "status",
              "accuracy_score", "ai_decision", "ai_reasoning", "ai_recommendation"]
    report_path = report_dir / "security_audit_report.csv"
    with report_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader(); writer.writerows(rows)
    summary = {"timestamp": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "source": str(input_dir), "output": str(output_dir), "report": str(report_path),
        "total_files": total_files, "processed": processed, "failed": failed,
        "findings": sum(r["status"] in {"REDACTED", "REVIEW_REQUIRED"} for r in rows),
        "review_required": sum(r["status"] == "REVIEW_REQUIRED" for r in rows),
        "ai_reviewed": ai_reviewed, "rows": rows}
    history_path = report_dir / "scan_history.json"
    try: history = json.loads(history_path.read_text(encoding="utf-8")) if history_path.exists() else []
    except (OSError, json.JSONDecodeError): history = []
    history.insert(0, {k: v for k, v in summary.items() if k != "rows"})
    history_path.write_text(json.dumps(history[:50], indent=2), encoding="utf-8")
    return summary
