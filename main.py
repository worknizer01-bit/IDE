from config.settings import INPUT_DIR, OUTPUT_DIR, REPORT_DIR
from modules.scan_service import scan_folder


def main():
    result = scan_folder(INPUT_DIR, OUTPUT_DIR, REPORT_DIR)
    print(f"\nCompleted. Processed: {result['processed']}; failed: {result['failed']}")
    print(f"Findings redacted: {result['findings']}")
    print(f"Sanitized copies: {OUTPUT_DIR}\nAudit report: {REPORT_DIR / 'security_audit_report.csv'}")
    print("A zero-match result does NOT prove a document is free of credentials.")


if __name__ == "__main__":
    main()
