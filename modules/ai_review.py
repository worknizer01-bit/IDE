"""Offline AI review helpers. Candidate secret values are deliberately never sent to the model."""
import json
import re


def review_scan_rows(rows, engine):
    reviewable = []
    for index, row in enumerate(rows):
        if row.get("status") not in {"REDACTED", "REVIEW_REQUIRED"}:
            continue
        value = row.get("candidate_credential", "")
        reviewable.append({
            "id": index,
            "file": row.get("file", ""),
            "location": row.get("candidate_location", ""),
            "category": row.get("categories", ""),
            "status": row.get("status", ""),
            "candidate_length": len(value),
            "has_upper": any(c.isupper() for c in value),
            "has_lower": any(c.islower() for c in value),
            "has_digit": any(c.isdigit() for c in value),
            "has_symbol": any(not c.isalnum() for c in value),
        })
    if not reviewable:
        return rows
    prompt = (
        "Review these deterministic credential-scanner findings. Secret values are intentionally omitted. "
        "Do not claim to verify the secret itself. For each id return confidence 0-100 that this is a genuine "
        "credential exposure based only on category and metadata, plus a short reason and recommendation. "
        "Return ONLY JSON: {\"reviews\":[{\"id\":0,\"confidence\":0,\"reason\":\"...\",\"recommendation\":\"...\",\"decision\":\"Likely credential|Needs human review|Likely false positive\"}]}\n"
        + json.dumps(reviewable, ensure_ascii=False)
    )
    raw = engine.run("Return the requested JSON only.", prompt, max_tokens=1400)
    match = re.search(r"\{.*\}", raw, re.S)
    parsed = json.loads(match.group(0)) if match else {}
    reviews = {int(x["id"]): x for x in parsed.get("reviews", []) if isinstance(x, dict) and "id" in x}
    for index, row in enumerate(rows):
        item = reviews.get(index)
        if item:
            try:
                score = max(0, min(100, int(item.get("confidence", 0))))
            except (TypeError, ValueError):
                score = 0
            row["accuracy_score"] = score
            row["ai_reasoning"] = str(item.get("reason", ""))[:500]
            row["ai_recommendation"] = str(item.get("recommendation", ""))[:300]
            row["ai_decision"] = str(item.get("decision", "Needs human review"))[:80]
        else:
            row["accuracy_score"] = ""
            row["ai_reasoning"] = "AI review did not return a valid assessment."
            row["ai_recommendation"] = "Manual verification required."
            row["ai_decision"] = "Needs human review"
    return rows
