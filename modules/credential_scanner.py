import difflib
import math
import re
from collections import Counter

# Label-driven detection is deliberately tolerant of separators, common
# abbreviations, and frequent spelling variants. Values are redacted, not
# entire paragraphs, so the procedure text remains readable.
LABELS = {
    "password": r"(?:pass(?:word|wd)?|pwd|passphrase|passcode)",
    "credential": r"(?:cred(?:ential|ntial)?s?\.?|login\s*details?|logon\s*details?)",
    "api_key": r"(?:api\s*key|access\s*key|secret\s*key|subscription\s*key)",
    "client_secret": r"(?:client\s*secret|app(?:lication)?\s*secret|shared\s*secret|secrets?)",
    "token": r"(?:access\s*token|refresh\s*token|auth(?:entication|orization)?\s*token|bearer\s*token)",
    "private_key": r"(?:private\s*key|ssh\s*key|certificate\s*private\s*key)",
    "connection_string": r"(?:connection\s*string|conn\s*str)",
    "database_credential": r"(?:db\s*(?:user(?:name)?|login|password)|database\s*(?:user(?:name)?|login|password))",
    "pin": r"(?:pin\s*code|security\s*pin|one[- ]time\s*password|\botp\b)",
    "snmp_community": r"(?:snmp\s*community(?:\s*string)?)",
    "encryption_key": r"(?:encryption\s*key|decryption\s*key|signing\s*key)",
}
LABEL_RE = re.compile(
    r"(?i)(?P<label>" + "|".join(f"(?:{v})" for v in LABELS.values()) +
    r")\s*(?:[:=]|\bis\b|\bwas\b|\s{1,3})\s*(?P<value>[^\r\n,;]{3,180})"
)
ASSIGNMENT_RE = re.compile(r"(?i)(?P<label>pwd|passwd|password|secret|token|api[_ -]?key|client[_ -]?secret)\s*[:=]\s*(?P<value>[^\s,;]{3,200})")
KNOWN_PATTERNS = {
    "aws_access_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "github_token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    "google_api_key": re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"),
    "private_key_header": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "jwt_token": re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    "connection_string": re.compile(r"(?i)(?:server|data source|host)=[^;\r\n]+;[^\r\n]*\b(?:password|pwd)=[^;\r\n]+"),
    "bearer_token": re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{12,}"),
}
FUZZY_LABELS = ("password", "passwd", "credential", "credentials", "secret", "token", "apikey", "clientsecret", "privatekey", "passphrase")
FUZZY_ASSIGNMENT_RE = re.compile(r"(?i)\b(?P<label>[a-z][a-z_-]{4,20})\b\s*(?:[:=]|\bis\b)\s*(?P<value>[^\r\n,;]{3,180})")

PLACEHOLDERS = {
    "yourpassword", "your_password", "passwordhere", "changeme",
    "replace_me", "redacted", "********", "xxxxxxxx", "example",
    "placeholder", "enterpassword", "your-secret", "fakepassword",
}

def _entropy(value):
    if not value:
        return 0.0
    counts = Counter(value)
    length = len(value)
    return -sum((n / length) * math.log2(n / length) for n in counts.values())

def _complex_secret(value):
    token = value.strip().strip("\"'()[]{}<>")
    if len(token) < 12 or len(token) > 128 or token.lower() in PLACEHOLDERS:
        return False
    groups = sum(bool(re.search(pattern, token)) for pattern in
                 (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]"))
    return groups >= 3 and _entropy(token) >= 3.35

def scan_text(value):
    if not isinstance(value, str) or not value:
        return []
    categories = set()
    for match in LABEL_RE.finditer(value):
        label = match.group("label").lower()
        categories.add(next((key for key, pattern in LABELS.items()
                             if re.fullmatch(pattern, label, re.I)), "credential"))
    for category, pattern in KNOWN_PATTERNS.items():
        if pattern.search(value):
            categories.add(category)
    for match in ASSIGNMENT_RE.finditer(value):
        categories.add("credential_value")
    for match in FUZZY_ASSIGNMENT_RE.finditer(value):
        label = re.sub(r"[^a-z]", "", match.group("label").lower())
        if any(difflib.SequenceMatcher(None, label, known).ratio() >= 0.82 for known in FUZZY_LABELS):
            categories.add("fuzzy_credential_label_review")
    # Standalone complex strings are a review signal; they are not proof of
    # a password. The UI/report labels them separately for human validation.
    for token in re.findall(r"(?<![A-Za-z0-9])[A-Za-z0-9!@#$%^&*()_+={}\[\]:;,.?~-]{12,128}(?![A-Za-z0-9])", value):
        if _complex_secret(token):
            categories.add("complex_secret_candidate_review")
            break
    return sorted(categories)

def find_candidates(value):
    """Return exact candidate strings and their character offsets in one text unit."""
    if not isinstance(value, str) or not value:
        return []
    candidates = []
    seen = set()

    def add(start, end, category):
        if end <= start:
            return
        candidate = value[start:end].strip()
        if not candidate:
            return
        key = (start, end, category)
        if key not in seen:
            seen.add(key)
            candidates.append({"candidate": candidate, "start": start, "end": end, "category": category})

    for match in LABEL_RE.finditer(value):
        label = match.group("label").lower()
        category = next((key for key, pattern in LABELS.items()
                         if re.fullmatch(pattern, label, re.I)), "credential")
        add(*match.span("value"), category)
    for match in ASSIGNMENT_RE.finditer(value):
        add(*match.span("value"), "credential_value")
    for match in FUZZY_ASSIGNMENT_RE.finditer(value):
        label = re.sub(r"[^a-z]", "", match.group("label").lower())
        if any(difflib.SequenceMatcher(None, label, known).ratio() >= 0.82 for known in FUZZY_LABELS):
            add(*match.span("value"), "fuzzy_credential_label_review")
    for category, pattern in KNOWN_PATTERNS.items():
        for match in pattern.finditer(value):
            add(*match.span(), category)
    for match in re.finditer(r"(?<![A-Za-z0-9])[A-Za-z0-9!@#$%^&*()_+={}\\[\\]:;,.?~-]{12,128}(?![A-Za-z0-9])", value):
        if _complex_secret(match.group()):
            add(*match.span(), "complex_secret_candidate_review")
    return sorted(candidates, key=lambda item: (item["start"], item["end"]))

def sanitize_text(value):
    if not isinstance(value, str):
        return value, []
    categories = scan_text(value)
    if not categories:
        return value, []
    spans = []
    for pattern in list(KNOWN_PATTERNS.values()) + [LABEL_RE, ASSIGNMENT_RE]:
        for match in pattern.finditer(value):
            if pattern is LABEL_RE or pattern is ASSIGNMENT_RE:
                start, end = match.span("value")
            else:
                start, end = match.span()
            if end > start:
                spans.append((start, end))
    for match in FUZZY_ASSIGNMENT_RE.finditer(value):
        label = re.sub(r"[^a-z]", "", match.group("label").lower())
        if any(difflib.SequenceMatcher(None, label, known).ratio() >= 0.82 for known in FUZZY_LABELS):
            spans.append(match.span("value"))
    # Redact only candidate strings with high complexity, not the surrounding
    # instructions. This is intentionally review-oriented, not certified DLP.
    if "complex_secret_candidate_review" in categories:
        for match in re.finditer(r"(?<![A-Za-z0-9])[A-Za-z0-9!@#$%^&*()_+={}\[\]:;,.?~-]{12,128}(?![A-Za-z0-9])", value):
            if _complex_secret(match.group()):
                spans.append(match.span())
    if not spans:
        return value, categories
    spans.sort()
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
