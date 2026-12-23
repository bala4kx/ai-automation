"""
AI Vision Invoice Scanner & Accounting Sync
-------------------------------------------
Reads sample receipt/invoice payloads from `sample_invoices.json`, extracts
structured accounting fields (vendor, invoice_date, invoice_number, line_items,
tax_amount, total_amount) using OpenAI or Gemini Vision/LLM APIs (with a
deterministic rule-based fallback), and appends each parsed invoice to
`invoice_log.csv` (representing a Google Sheets accounting log).
"""

import csv
import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
INPUT_INVOICES_FILE = BASE_DIR / "sample_invoices.json"
LOG_CSV_FILE = BASE_DIR / "invoice_log.csv"

CSV_HEADERS = [
    "processed_at_utc",
    "source_file",
    "vendor",
    "invoice_date",
    "invoice_number",
    "line_items",
    "tax_amount",
    "total_amount",
    "extraction_source",
]


def load_invoices(file_path: Path) -> list[dict[str, str]]:
    """Load sample invoice payloads from JSON."""
    with file_path.open("r", encoding="utf-8") as f:
        return json.load(f)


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


def build_extraction_prompt(raw_text: str) -> str:
    """Create a structured prompt for invoice field extraction."""
    return (
        "You are an accounting automation agent. Extract the following fields from "
        "the invoice text below and return ONLY valid JSON with these exact keys:\n"
        '- "vendor": string\n'
        '- "invoice_date": YYYY-MM-DD string\n'
        '- "invoice_number": string\n'
        '- "line_items": array of concise item strings\n'
        '- "tax_amount": number (float)\n'
        '- "total_amount": number (float)\n\n'
        f"Invoice Text:\n{raw_text}\n"
    )


def extract_with_openai(raw_text: str, api_key: str) -> dict[str, Any]:
    """Extract structured invoice fields using OpenAI Chat Completions (Vision-capable)."""
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    payload = {
        "model": model,
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "Return only valid JSON."},
            {"role": "user", "content": build_extraction_prompt(raw_text)},
        ],
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    response = _post_json("https://api.openai.com/v1/chat/completions", payload, headers)
    return _extract_json_block(response["choices"][0]["message"]["content"])


def extract_with_gemini(raw_text: str, api_key: str) -> dict[str, Any]:
    """Extract structured invoice fields using Google Gemini REST API."""
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": build_extraction_prompt(raw_text)}]}],
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json",
        },
    }
    response = _post_json(url, payload, {"Content-Type": "application/json"})
    return _extract_json_block(response["candidates"][0]["content"]["parts"][0]["text"])


def extract_with_fallback(raw_text: str) -> dict[str, Any]:
    """Deterministic regex/rule-based fallback when no API key is configured."""
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    vendor = lines[0] if lines else "Unknown Vendor"

    inv_match = re.search(
        r"(?:Invoice\s*(?:Number|No|#)|Receipt\s*/\s*Invoice\s*#)\s*:\s*([A-Za-z0-9\-]+)",
        raw_text,
        re.IGNORECASE,
    )
    invoice_number = inv_match.group(1) if inv_match else "N/A"

    date_match = re.search(r"(\d{4}-\d{2}-\d{2})", raw_text)
    invoice_date = date_match.group(1) if date_match else "N/A"

    line_items = [ln.lstrip("- ").strip() for ln in lines if ln.startswith("- ")]

    tax_match = re.search(r"(?:Sales\s+)?Tax(?:\s*\([^)]+\))?\s*:\s*\$([0-9,]+\.\d{2})", raw_text, re.IGNORECASE)
    tax_amount = float(tax_match.group(1).replace(",", "")) if tax_match else 0.0

    total_match = re.search(
        r"(?:Total\s+Amount|Amount\s+Paid\s*/\s*Total|Total)\s*:\s*\$([0-9,]+\.\d{2})",
        raw_text,
        re.IGNORECASE,
    )
    total_amount = float(total_match.group(1).replace(",", "")) if total_match else 0.0

    return {
        "vendor": vendor,
        "invoice_date": invoice_date,
        "invoice_number": invoice_number,
        "line_items": line_items,
        "tax_amount": tax_amount,
        "total_amount": total_amount,
    }


def extract_invoice_fields(raw_text: str) -> tuple[dict[str, Any], str]:
    """Route extraction to OpenAI, Gemini, or rule-based fallback."""
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()

    if openai_key:
        try:
            return extract_with_openai(raw_text, openai_key), "openai"
        except Exception as exc:
            print(f"[WARN] OpenAI API failed ({exc}); using rule-based fallback.")

    if gemini_key:
        try:
            return extract_with_gemini(raw_text, gemini_key), "gemini"
        except Exception as exc:
            print(f"[WARN] Gemini API failed ({exc}); using rule-based fallback.")

    return extract_with_fallback(raw_text), "rule_based_fallback"


def append_to_invoice_log(
    source_file: str, parsed: dict[str, Any], source: str, csv_path: Path
) -> None:
    """Append a parsed invoice record to invoice_log.csv."""
    file_exists = csv_path.exists()
    items = parsed.get("line_items", [])
    items_str = " | ".join(items) if isinstance(items, list) else str(items)

    row = {
        "processed_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": source_file,
        "vendor": parsed.get("vendor", ""),
        "invoice_date": parsed.get("invoice_date", ""),
        "invoice_number": parsed.get("invoice_number", ""),
        "line_items": items_str,
        "tax_amount": f"{float(parsed.get('tax_amount', 0.0)):.2f}",
        "total_amount": f"{float(parsed.get('total_amount', 0.0)):.2f}",
        "extraction_source": source,
    }

    with csv_path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)


def main() -> None:
    """Run the end-to-end invoice scanning and accounting sync pipeline."""
    invoices = load_invoices(INPUT_INVOICES_FILE)
    print(f"Loaded {len(invoices)} invoices from {INPUT_INVOICES_FILE.name}.\n")

    grand_total = 0.0
    for inv in invoices:
        source_file = inv.get("source_file", "unknown")
        parsed, source = extract_invoice_fields(inv.get("raw_text", ""))
        append_to_invoice_log(source_file, parsed, source, LOG_CSV_FILE)

        total = float(parsed.get("total_amount", 0.0))
        grand_total += total
        print(
            f"[OK] {source_file} -> {parsed.get('vendor')} | "
            f"#{parsed.get('invoice_number')} | {parsed.get('invoice_date')} | "
            f"Tax: ${float(parsed.get('tax_amount', 0.0)):.2f} | "
            f"Total: ${total:.2f} ({source})"
        )

    print(f"\n[DONE] Synced {len(invoices)} invoices (Grand Total: ${grand_total:.2f}) to {LOG_CSV_FILE.name}.")


if __name__ == "__main__":
    main()
