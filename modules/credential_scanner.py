import re
from collections import Counter
import math

# Explicit credential labels must be followed by a delimiter and a plausible value.
LABELS = {
    "password": r"(?:password|passwd|pwd|passphrase|passcode)",
    "credential": r"(?:credentials?|login\s*details?|logon\s*details?)",
    "api_key": r"(?:api\s*key|access\s*key|subscription\s*key)",
    "client_secret": r"(?:client\s*secret|app(?:lication)?\s*secret|shared\s*secret)",
    "token": r"(?:access\s*token|refresh\s*token|auth(?:entication|orization)?\s*token|bearer\s*token)",
    "private_key": r"(?:private\s*key|ssh\s*key|certificate\s*private\s*key)",
    "connection_string": r"(?:connection\s*string|conn\s*str)",
    "database_credential": r"(?:db\s*(?:user(?:name)?|login|password)|database\s*(?:user(?:name)?|login|password))",
    "pin": r"(?:pin(?:\s*code)?|security\s*pin|one[- ]time\s*password|otp)",
    "snmp_community": r"(?:snmp\s*community(?:\s*string)?)",
    "encryption_key": r"(?:encryption|decryption|signing)\s*key",
}
LABEL_RE = re.compile(
    r"(?i)(?P<label>" + "|".join(f"(?:{v})" for v in LABELS.values()) +
    r")\s*(?::|=|\bis\b|\bwas\b)\s*(?P<value>[^,\r\n;]{1,180})"
)
ASSIGNMENT_RE = re.compile(
    r"(?i)(?P<label>pwd|passwd|password|secret|token|api[_ -]?key|client[_ -]?secret)"
    r"\s*[:=]\s*(?P<value>[^\s,;]{3,200})"
)
KNOWN_PATTERNS = {
    "aws_access_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "github_token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    "google_api_key": re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"),
    "private_key_header": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "jwt_token": re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    "connection_string": re.compile(r"(?i)(?:server|data source|host)=[^;\r\n]+;[^\r\n]*\b(?:password|pwd)=[^;\r\n]+"),
    "bearer_token": re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{12,}"),
}
PLACEHOLDERS = {
    "yourpassword", "your_password", "passwordhere", "changeme", "replace_me",
    "redacted", "********", "xxxxxxxx", "example", "placeholder", "enterpassword",
    "your-secret", "fakepassword", "reset", "request", "code", "required",
    "below", "same", "different",
}

def _entropy(value):
    counts = Counter(value)
    length = len(value)
    return -sum((n / length) * math.log2(n / length) for n in counts.values()) if length else 0.0

def _clean_value(value):
    return value.strip().strip(" " + chr(9) + chr(10) + chr(13) + "\"'()[]{}<>.!")

def _looks_like_credential_value(value, category=""):
    token = _clean_value(value)
    normalized = re.sub(r"[^a-z0-9]", "", token.lower())
    if not token or normalized in PLACEHOLDERS:
        return False
    if category == "pin" and re.fullmatch(r"\d{4,8}", token):
        return True
    if re.search(r"\s", token) or len(token) < 8 or len(token) > 180:
        return False
    groups = sum(bool(re.search(pattern, token)) for pattern in
                 (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]"))
    return groups >= 2 and (_entropy(token) >= 2.2 or len(token) >= 14)

def _label_category(label):
    for category, pattern in LABELS.items():
        if re.fullmatch(pattern, label, re.I):
            return category
    return "credential"

def scan_text(value):
    if not isinstance(value, str) or not value:
        return []
    categories = set()
    for match in LABEL_RE.finditer(value):
        category = _label_category(match.group("label"))
        if _looks_like_credential_value(match.group("value"), category):
            categories.add(category)
    for category, pattern in KNOWN_PATTERNS.items():
        if pattern.search(value):
            categories.add(category)
    for match in ASSIGNMENT_RE.finditer(value):
        if _looks_like_credential_value(match.group("value")):
            categories.add("credential_value")
    # Only inspect standalone mixed-character strings. Do not score fragments
    # spanning words, hyphenated labels, CVE identifiers, or ordinary filenames.
    token_pattern = r"(?<![A-Za-z0-9])[A-Za-z0-9!@#$%^&*()_+=:;,.?~]{12,128}(?![A-Za-z0-9])"
    for match in re.finditer(token_pattern, value):
        token = match.group()
        if re.search(r"(?i)CVE[-_]?\d{4}[-_]\d+", value):
            continue
        if re.search(r"[A-Za-z]", token) and re.search(r"\d", token) and re.search(r"[^A-Za-z0-9]", token):
            if _looks_like_credential_value(token):
                categories.add("complex_secret_candidate_review")
                break
    return sorted(categories)

def find_candidates(value):
    if not isinstance(value, str) or not value:
        return []
    candidates, seen = [], set()
    def add(start, end, category):
        candidate = value[start:end]
        key = (start, end, category)
        if key not in seen and candidate:
            seen.add(key)
            candidates.append({"candidate": candidate, "start": start, "end": end, "category": category})
    for match in LABEL_RE.finditer(value):
        category = _label_category(match.group("label"))
        if _looks_like_credential_value(match.group("value"), category):
            start, end = match.span("value")
            add(start, end, category)
    for match in ASSIGNMENT_RE.finditer(value):
        if _looks_like_credential_value(match.group("value")):
            add(*match.span("value"), "credential_value")
    for category, pattern in KNOWN_PATTERNS.items():
        for match in pattern.finditer(value):
            add(*match.span(), category)
    token_pattern = r"(?<![A-Za-z0-9])[A-Za-z0-9!@#$%^&*()_+=:;,.?~]{12,128}(?![A-Za-z0-9])"
    for match in re.finditer(token_pattern, value):
        token = match.group()
        if re.search(r"(?i)CVE[-_]?\d{4}[-_]\d+", value):
            continue
        if re.search(r"[A-Za-z]", token) and re.search(r"\d", token) and re.search(r"[^A-Za-z0-9]", token) and _looks_like_credential_value(token):
            add(*match.span(), "complex_secret_candidate_review")
    return sorted(candidates, key=lambda item: (item["start"], item["end"]))

def sanitize_text(value):
    if not isinstance(value, str):
        return value, []
    candidates = find_candidates(value)
    if not candidates:
        return value, []
    spans = sorted((item["start"], item["end"]) for item in candidates)
    categories = sorted({item["category"] for item in candidates})
    merged = []
    for start, end in spans:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    cleaned = value
    for start, end in reversed(merged):
        cleaned = cleaned[:start] + "[REDACTED]" + cleaned[end:]
    return cleaned, categories
