import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from .excel_processor import process_excel
from .word_processor import process_word

SUPPORTED_EXTENSIONS = {".xlsx", ".xlsm", ".docx"}


def scan_folder(input_dir, output_dir, report_dir):
    input_dir = Path(input_dir).resolve()
    output_dir = Path(output_dir).resolve()
    report_dir = Path(report_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    processed = 0
    failed = 0

    for source in input_dir.rglob("*"):
        if not source.is_file() or source.name.startswith("~$"):
            continue
        if source.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        # Never scan generated output if the destination is inside the source tree.
        if output_dir == source or output_dir in source.parents:
            continue

        relative = source.relative_to(input_dir)
        destination = output_dir / relative
        try:
            if source.suffix.lower() in {".xlsx", ".xlsm"}:
                findings = process_excel(source, destination)
            else:
                findings = process_word(source, destination)
            processed += 1
            if findings:
                for item in findings:
                    rows.append({
                        "file": str(relative),
                        "location": item["location"],
                        "categories": "; ".join(item["categories"]),
                        "status": "REDACTED",
                    })
            else:
                rows.append({
                    "file": str(relative),
                    "location": "",
                    "categories": "",
                    "status": "NO_PATTERN_MATCH",
                })
        except Exception as exc:
            failed += 1
            rows.append({
                "file": str(relative),
                "location": "",
                "categories": "",
                "status": f"ERROR: {type(exc).__name__}",
            })

    report_path = report_dir / "security_audit_report.csv"
    with report_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["file", "location", "categories", "status"],
        )
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "timestamp": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "source": str(input_dir),
        "output": str(output_dir),
        "report": str(report_path),
        "processed": processed,
        "failed": failed,
        "findings": sum(1 for row in rows if row["status"] == "REDACTED"),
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
