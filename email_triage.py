"""
Autonomous Customer Support & Intelligent Email Triage
------------------------------------------------------
Reads incoming customer emails from `sample_emails.json`, classifies
sentiment, urgency, and category using OpenAI or Gemini (with a deterministic
rule-based fallback), matches the best answer from `support_kb.csv`, drafts
polite replies to `drafted_replies.json`, and sends/previews Slack alerts
for High-urgency tickets.
"""

import csv
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
INPUT_EMAILS_FILE = BASE_DIR / "sample_emails.json"
KB_FILE = BASE_DIR / "support_kb.csv"
OUTPUT_DRAFTS_FILE = BASE_DIR / "drafted_replies.json"


def load_emails(file_path: Path) -> list[dict[str, str]]:
    """Load incoming customer emails from JSON."""
    with file_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_knowledge_base(file_path: Path) -> list[dict[str, str]]:
    """Load FAQ entries from support_kb.csv."""
    with file_path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _post_json(url: str, payload: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
    """Send an HTTP POST request with a JSON body and return parsed JSON."""
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _extract_json_block(text: str) -> dict[str, Any]:
    """Extract a JSON object from raw model output (handles markdown fences)."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    return json.loads(cleaned)


def build_classification_prompt(email: dict[str, str]) -> str:
    """Build a structured prompt for email triage classification."""
    return (
        "You are an autonomous customer support triage agent. Classify the email below "
        "and return ONLY valid JSON with these exact keys:\n"
        '- "sentiment": "Positive", "Neutral", or "Negative"\n'
        '- "urgency": "High" or "Normal"\n'
        '- "category": "Billing", "Technical", or "General"\n\n'
        f"From: {email.get('from', '')}\n"
        f"Subject: {email.get('subject', '')}\n"
        f"Body: {email.get('body', '')}\n"
    )


def classify_with_openai(email: dict[str, str], api_key: str) -> dict[str, str]:
    """Classify an email using the OpenAI Chat Completions API."""
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    payload = {
        "model": model,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "Return only valid JSON."},
            {"role": "user", "content": build_classification_prompt(email)},
        ],
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    response = _post_json("https://api.openai.com/v1/chat/completions", payload, headers)
    return _extract_json_block(response["choices"][0]["message"]["content"])


def classify_with_gemini(email: dict[str, str], api_key: str) -> dict[str, str]:
    """Classify an email using the Google Gemini REST API."""
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": build_classification_prompt(email)}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }
    response = _post_json(url, payload, {"Content-Type": "application/json"})
    return _extract_json_block(response["candidates"][0]["content"]["parts"][0]["text"])


def classify_with_fallback(email: dict[str, str]) -> dict[str, str]:
    """Deterministic rule-based fallback when no API key is configured."""
    text = f"{email.get('subject', '')} {email.get('body', '')}".lower()

    if any(k in text for k in ["invoice", "charged", "refund", "billing", "seat", "prorated"]):
        category = "Billing"
    elif any(k in text for k in ["webhook", "401", "error", "bug", "api", "signature", "v2.4"]):
        category = "Technical"
    else:
        category = "General"

    if any(k in text for k in ["urgent", "immediately", "double charged", "outage", "401"]):
        urgency = "High" if any(k in text for k in ["urgent", "immediately", "double charged", "outage"]) else "Normal"
    else:
        urgency = "Normal"

    if any(k in text for k in ["double charged", "immediately", "failing", "error"]):
        sentiment = "Negative"
    elif any(k in text for k in ["enjoying", "thank", "great", "love"]):
        sentiment = "Positive"
    else:
        sentiment = "Neutral"

    return {
        "sentiment": sentiment,
        "urgency": urgency,
        "category": category,
    }


def classify_email(email: dict[str, str]) -> tuple[dict[str, str], str]:
    """Route email classification to OpenAI, Gemini, or rule-based fallback."""
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()

    if openai_key:
        try:
            return classify_with_openai(email, openai_key), "openai"
        except Exception as exc:
            print(f"[WARN] OpenAI API failed ({exc}); using rule-based fallback.")

    if gemini_key:
        try:
            return classify_with_gemini(email, gemini_key), "gemini"
        except Exception as exc:
            print(f"[WARN] Gemini API failed ({exc}); using rule-based fallback.")

    return classify_with_fallback(email), "rule_based_fallback"


def search_knowledge_base(
    email: dict[str, str], category: str, kb_rows: list[dict[str, str]]
) -> dict[str, str]:
    """Find the best matching KB article using category + keyword overlap."""
    email_tokens = set(
        re.findall(r"[a-z0-9]+", f"{email.get('subject', '')} {email.get('body', '')}".lower())
    )
    best_row = kb_rows[0]
    best_score = -1

    for row in kb_rows:
        kb_tokens = set(
            re.findall(r"[a-z0-9]+", f"{row.get('Question', '')} {row.get('Standard_Answer', '')}".lower())
        )
        overlap = len(email_tokens & kb_tokens)
        category_bonus = 3 if row.get("Category", "").lower() == category.lower() else 0
        total = overlap + category_bonus
        if total > best_score:
            best_score = total
            best_row = row

    return best_row


def draft_reply(email: dict[str, str], classification: dict[str, str], kb_match: dict[str, str]) -> str:
    """Compose a polite, context-aware customer support reply."""
    sender = email.get("from", "there").split("@")[0].replace(".", " ").title()
    urgency_note = (
        "We have prioritized your request as High urgency and escalated it to our on-call specialist.\n\n"
        if classification.get("urgency") == "High"
        else ""
    )
    return (
        f"Hi {sender},\n\n"
        f"Thank you for reaching out regarding \"{email.get('subject', 'your inquiry')}\".\n\n"
        f"{urgency_note}"
        f"{kb_match.get('Standard_Answer', '')}\n\n"
        "Please let us know if you need any further assistance.\n\n"
        "Best regards,\n"
        "Customer Support Team"
    )


def send_slack_alert(email: dict[str, str], classification: dict[str, str]) -> None:
    """Print or post a Slack alert for High-urgency tickets."""
    message = (
        f"[HIGH URGENCY] {classification.get('category')} Ticket ({email.get('id')})\n"
        f"From: {email.get('from')} | Sentiment: {classification.get('sentiment')}\n"
        f"Subject: {email.get('subject')}"
    )
    webhook_url = os.getenv("SLACK_WEBHOOK_URL", "").strip()
    if not webhook_url:
        print("\n--- SLACK ALERT PREVIEW (High Urgency) ---")
        print(message)
        print("------------------------------------------")
        return

    try:
        body = json.dumps({"text": message}).encode("utf-8")
        req = urllib.request.Request(
            webhook_url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            print(f"[OK] Slack alert sent (HTTP {resp.status}).")
    except urllib.error.URLError as exc:
        print(f"[WARN] Slack webhook failed ({exc}). Preview:\n{message}")


def main() -> None:
    """Run the end-to-end email triage pipeline."""
    emails = load_emails(INPUT_EMAILS_FILE)
    kb_rows = load_knowledge_base(KB_FILE)
    results: list[dict[str, Any]] = []

    print(f"Loaded {len(emails)} emails and {len(kb_rows)} KB articles.")

    for email in emails:
        classification, source = classify_email(email)
        kb_match = search_knowledge_base(email, classification["category"], kb_rows)
        reply_text = draft_reply(email, classification, kb_match)

        results.append(
            {
                "id": email.get("id"),
                "from": email.get("from"),
                "subject": email.get("subject"),
                "classification": classification,
                "classification_source": source,
                "matched_kb_question": kb_match.get("Question"),
                "drafted_reply": reply_text,
                "processed_at_utc": datetime.now(timezone.utc).isoformat(),
            }
        )

        if classification.get("urgency") == "High":
            send_slack_alert(email, classification)

    with OUTPUT_DRAFTS_FILE.open("w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print(f"\n[DONE] Processed {len(results)} emails. Saved drafts to {OUTPUT_DRAFTS_FILE.name}.")


if __name__ == "__main__":
    main()
