"""
Multi-Source Lead Routing & Instant AI Qualification
----------------------------------------------------
Reads incoming B2B leads from a local JSON or CSV file, qualifies each lead
using OpenAI or Gemini (with a deterministic rule-based fallback), logs results
to `leads_tracker.csv` (simulating an Airtable CRM), and sends/previews a
formatted Slack alert.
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
DEFAULT_INPUT_FILE = BASE_DIR / "sample_leads.json"
TRACKER_CSV_FILE = BASE_DIR / "leads_tracker.csv"

CSV_HEADERS = [
    "timestamp_utc",
    "name",
    "email",
    "company",
    "company_size",
    "budget_and_details",
    "score",
    "priority",
    "talking_point_1",
    "talking_point_2",
    "qualification_source",
]


def load_leads(file_path: Path) -> list[dict[str, str]]:
    """Load lead records from a JSON or CSV file."""
    if not file_path.exists():
        raise FileNotFoundError(f"Input file not found: {file_path}")

    suffix = file_path.suffix.lower()
    if suffix == ".json":
        with file_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError("JSON input must be a list of lead objects.")
        return data

    if suffix == ".csv":
        with file_path.open("r", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    raise ValueError(f"Unsupported input format: {suffix}. Use .json or .csv.")


def build_qualification_prompt(lead: dict[str, str]) -> str:
    """Create a structured prompt for LLM-based B2B lead qualification."""
    return (
        "You are a senior B2B sales operations analyst. Evaluate the following lead "
        "and return ONLY valid JSON with these exact keys:\n"
        '- "score": integer from 1 to 10\n'
        '- "priority": one of "Hot", "Warm", or "Cold"\n'
        '- "talking_points": array of exactly 2 concise B2B sales bullets\n\n'
        f"Lead Details:\n"
        f"- Name: {lead.get('name', 'N/A')}\n"
        f"- Email: {lead.get('email', 'N/A')}\n"
        f"- Company: {lead.get('company', 'N/A')}\n"
        f"- Company Size: {lead.get('company_size', 'N/A')}\n"
        f"- Budget & Details: {lead.get('budget_and_details', 'N/A')}\n"
    )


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


def qualify_with_openai(lead: dict[str, str], api_key: str) -> dict[str, Any]:
    """Qualify a lead using the OpenAI Chat Completions API."""
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    payload = {
        "model": model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "Return only valid JSON."},
            {"role": "user", "content": build_qualification_prompt(lead)},
        ],
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    response = _post_json("https://api.openai.com/v1/chat/completions", payload, headers)
    content = response["choices"][0]["message"]["content"]
    return _extract_json_block(content)


def qualify_with_gemini(lead: dict[str, str], api_key: str) -> dict[str, Any]:
    """Qualify a lead using the Google Gemini REST API."""
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": build_qualification_prompt(lead)}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }
    response = _post_json(url, payload, {"Content-Type": "application/json"})
    content = response["candidates"][0]["content"]["parts"][0]["text"]
    return _extract_json_block(content)


def qualify_with_fallback(lead: dict[str, str]) -> dict[str, Any]:
    """
    Deterministic rule-based fallback when no API key is configured
    or an API request fails.
    """
    text = f"{lead.get('company_size', '')} {lead.get('budget_and_details', '')}".lower()
    score = 4

    # Evaluate budget & buying intent signals
    if any(k in text for k in ["approved", "$45,000", "demo", "ready", "q2", "enterprise"]):
        score += 4
    elif any(k in text for k in ["exploring", "budget around", "months", "implement"]):
        score += 2
    elif any(k in text for k in ["free", "just browsing", "no current budget"]):
        score -= 2

    # Evaluate company size signals
    if any(k in text for k in ["250", "500", "100+", "12 regional"]):
        score += 1
    elif any(k in text for k in ["35-50", "50"]):
        score += 1

    score = max(1, min(10, score))

    if score >= 8:
        priority = "Hot"
        talking_points = [
            f"Anchor the discovery call on {lead.get('company', 'their team')}'s multi-team rollout timeline and ROI.",
            "Propose a live technical demo this week covering CRM routing, SLA alerts, and security.",
        ]
    elif score >= 5:
        priority = "Warm"
        talking_points = [
            f"Share a lightweight ROI case study tailored to {lead.get('company', 'mid-sized teams')} ({lead.get('company_size', 'growing org')}).",
            "Clarify their 2-3 month implementation milestones and monthly budget flexibility.",
        ]
    else:
        priority = "Cold"
        talking_points = [
            "Enroll in an automated educational nurture sequence with self-serve templates.",
            "Avoid manual AE outreach until budget or active project timeline emerges.",
        ]

    return {
        "score": score,
        "priority": priority,
        "talking_points": talking_points,
    }


def qualify_lead(lead: dict[str, str]) -> tuple[dict[str, Any], str]:
    """Route lead qualification to OpenAI, Gemini, or rule-based fallback."""
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()

    if openai_key:
        try:
            return qualify_with_openai(lead, openai_key), "openai"
        except Exception as exc:
            print(f"[WARN] OpenAI API failed ({exc}); falling back to rule-based scoring.")

    if gemini_key:
        try:
            return qualify_with_gemini(lead, gemini_key), "gemini"
        except Exception as exc:
            print(f"[WARN] Gemini API failed ({exc}); falling back to rule-based scoring.")

    return qualify_with_fallback(lead), "rule_based_fallback"


def append_to_tracker_csv(
    lead: dict[str, str], qualification: dict[str, Any], source: str, csv_path: Path
) -> None:
    """Append a qualified lead record to leads_tracker.csv (Airtable stand-in)."""
    file_exists = csv_path.exists()
    talking_points = qualification.get("talking_points", [])
    tp1 = talking_points[0] if len(talking_points) > 0 else ""
    tp2 = talking_points[1] if len(talking_points) > 1 else ""

    row = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "name": lead.get("name", ""),
        "email": lead.get("email", ""),
        "company": lead.get("company", ""),
        "company_size": lead.get("company_size", ""),
        "budget_and_details": lead.get("budget_and_details", ""),
        "score": qualification.get("score", ""),
        "priority": qualification.get("priority", ""),
        "talking_point_1": tp1,
        "talking_point_2": tp2,
        "qualification_source": source,
    }

    with csv_path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)


def format_slack_message(lead: dict[str, str], qualification: dict[str, Any], source: str) -> str:
    """Format a clean Slack notification message for the sales channel."""
    priority = qualification.get("priority", "Warm")
    badge = {"Hot": "[HOT]", "Warm": "[WARM]", "Cold": "[COLD]"}.get(priority, "[LEAD]")
    points = qualification.get("talking_points", [])
    bullets = "\n".join(f"  - {pt}" for pt in points)

    return (
        f"{badge} New Qualified Lead: {lead.get('name')} ({lead.get('company')})\n"
        f"Score: {qualification.get('score')}/10 | Priority: {priority} | Source: {source}\n"
        f"Email: {lead.get('email')} | Size: {lead.get('company_size')}\n"
        f"Talking Points:\n{bullets}"
    )


def send_slack_alert(message: str) -> None:
    """Post the alert to SLACK_WEBHOOK_URL, or print a terminal preview if unset."""
    webhook_url = os.getenv("SLACK_WEBHOOK_URL", "").strip()
    if not webhook_url:
        print("\n--- SLACK ALERT PREVIEW (SLACK_WEBHOOK_URL not set) ---")
        print(message)
        print("-------------------------------------------------------")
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
        print(f"[WARN] Failed to send Slack webhook ({exc}). Preview below:")
        print(message)


def main() -> None:
    """Run the end-to-end lead routing and qualification pipeline."""
    leads = load_leads(DEFAULT_INPUT_FILE)
    print(f"Loaded {len(leads)} leads from {DEFAULT_INPUT_FILE.name}.")

    for lead in leads:
        qualification, source = qualify_lead(lead)
        append_to_tracker_csv(lead, qualification, source, TRACKER_CSV_FILE)
        slack_msg = format_slack_message(lead, qualification, source)
        send_slack_alert(slack_msg)

    print(f"\n[DONE] Qualified {len(leads)} leads. Saved to {TRACKER_CSV_FILE.name}.")


if __name__ == "__main__":
    main()
