import re

PATTERNS = {
    "password": re.compile(r"(?i)\b(password|passwd|pwd)\b\s*[:=]\s*\S+"),
    "api_key": re.compile(r"(?i)\b(api[_ -]?key|access[_ -]?key)\b\s*[:=]\s*\S+"),
    "client_secret": re.compile(r"(?i)\b(client[_ -]?secret|app[_ -]?secret)\b\s*[:=]\s*\S+"),
    "token": re.compile(r"(?i)\b(access[_ -]?token|auth[_ -]?token|bearer)\b\s*[:= ]\s*\S+"),
    "aws_access_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "private_key_header": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "connection_string": re.compile(r"(?i)(?:Server|Data Source)=[^;]+;[^\n]*\b(?:Password|Pwd)=[^;]+"),
}

def scan_text(value):
    if not isinstance(value, str):
        return []
    return [category for category, pattern in PATTERNS.items() if pattern.search(value)]

def sanitize_text(value):
    if not isinstance(value, str):
        return value, []
    categories = scan_text(value)
    return ("[REDACTED]", categories) if categories else (value, [])
