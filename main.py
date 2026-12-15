import csv
from config.settings import INPUT_DIR, OUTPUT_DIR, REPORT_DIR, SUPPORTED_EXTENSIONS
from modules.excel_processor import process_excel
from modules.word_processor import process_word

def main():
    rows, processed, failed = [], 0, 0
    for source in INPUT_DIR.rglob("*"):
        if not source.is_file() or source.name.startswith("~$") or source.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        relative = source.relative_to(INPUT_DIR)
        destination = OUTPUT_DIR / relative
        try:
            findings = process_excel(source, destination) if source.suffix.lower() in {".xlsx", ".xlsm"} else process_word(source, destination)
            processed += 1
            if findings:
                for item in findings:
                    rows.append({"file": str(relative), "location": item["location"], "categories": "; ".join(item["categories"]), "status": "REDACTED"})
            else:
                rows.append({"file": str(relative), "location": "", "categories": "", "status": "NO_PATTERN_MATCH"})
            print(f"Processed: {relative} ({len(findings)} finding(s))")
        except Exception as exc:
            failed += 1
            rows.append({"file": str(relative), "location": "", "categories": "", "status": f"ERROR: {type(exc).__name__}"})
            print(f"Failed: {relative} ({type(exc).__name__})")
    report = REPORT_DIR / "security_audit_report.csv"
    with report.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=["file", "location", "categories", "status"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nCompleted. Processed: {processed}; failed: {failed}")
    print(f"Sanitized copies: {OUTPUT_DIR}\nAudit report: {report}")
    print("A zero-match result does NOT prove a document is free of credentials.")

if __name__ == "__main__":
    main()
