from pathlib import Path
from .credential_scanner import sanitize_text, find_candidates

TEXT_EXTENSIONS = {
    ".xml", ".txt", ".csv", ".tsv", ".json", ".yaml", ".yml",
    ".ini", ".conf", ".config", ".properties", ".log", ".md",
    ".html", ".htm", ".sql", ".ps1", ".bat", ".cmd", ".sh",
    ".env", ".toml", ".java", ".py", ".js", ".ts", ".cs",
    ".vbs", ".reg", ".rdp"
}


def process_text_file(source: Path, destination: Path):
    raw = source.read_bytes()
    encoding = "utf-8"
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            content = raw.decode("utf-16")
            encoding = "utf-16"
        except UnicodeDecodeError:
            raise ValueError("Unsupported text encoding or binary content")
    findings = []
    cleaned_lines = []
    for line_number, line in enumerate(content.splitlines(keepends=True), 1):
        cleaned, categories = sanitize_text(line)
        if categories:
            for candidate in find_candidates(line):
                findings.append({
                    "location": f"line {line_number}",
                    "candidate_location": f"line {line_number}, characters {candidate['start'] + 1}-{candidate['end']}",
                    "candidate_credential": candidate["candidate"],
                    "categories": categories,
                })
        cleaned_lines.append(cleaned)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("".join(cleaned_lines), encoding=encoding)
    return findings
