"""
End-to-End Multi-Agent Enterprise Operations System (Capstone)
--------------------------------------------------------------
Simulates a 5-stage multi-agent enterprise onboarding pipeline:
1. Intake Agent: categorizes client tier/priority via OpenAI/Gemini (or fallback).
2. Contract Agent: generates Markdown onboarding agreements in `contracts/`.
3. Payment Verification Agent: verifies simulated payment webhook payloads.
4. Slack Ops Agent: posts or previews Slack channel creation & kickoff alerts.
5. Executive Digest Agent: compiles a weekly summary into `executive_digest.md`.
"""

import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
INPUT_CLIENTS_FILE = BASE_DIR / "sample_clients.json"
CONTRACTS_DIR = BASE_DIR / "contracts"
DIGEST_FILE = BASE_DIR / "executive_digest.md"


def _post_json(url: str, payload: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
    """Send an HTTP POST request with a JSON body and return parsed JSON."""
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _extract_json_block(text: str) -> dict[str, Any]:
    """Extract a JSON object from raw model output."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    return json.loads(cleaned)


def intake_agent(client: dict[str, Any]) -> tuple[dict[str, str], str]:
    """Stage 1: Categorize client tier and priority via OpenAI, Gemini, or fallback."""
    prompt = (
        "Classify this enterprise client onboarding request and return ONLY valid JSON "
        'with keys "tier" ("Enterprise", "Growth", or "Starter") and '
        '"priority" ("P1-High", "P2-Medium", or "P3-Standard"):\n'
        f"Company: {client.get('company')}\n"
        f"Package: {client.get('package')}\n"
        f"Contract Value: ${client.get('contract_value_usd')}\n"
        f"Scope: {client.get('scope')}\n"
    )

    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    if openai_key:
        try:
            resp = _post_json(
                "https://api.openai.com/v1/chat/completions",
                {
                    "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": prompt}],
                },
                {"Content-Type": "application/json", "Authorization": f"Bearer {openai_key}"},
            )
            return _extract_json_block(resp["choices"][0]["message"]["content"]), "openai"
        except Exception as exc:
            print(f"[WARN] OpenAI failed ({exc}); using rule-based fallback.")

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        try:
            model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}"
            resp = _post_json(
                url,
                {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
                },
                {"Content-Type": "application/json"},
            )
            return _extract_json_block(resp["candidates"][0]["content"]["parts"][0]["text"]), "gemini"
        except Exception as exc:
            print(f"[WARN] Gemini failed ({exc}); using rule-based fallback.")

    value = float(client.get("contract_value_usd", 0))
    if value >= 20000:
        return {"tier": "Enterprise", "priority": "P1-High"}, "rule_based_fallback"
    if value >= 8000:
        return {"tier": "Growth", "priority": "P2-Medium"}, "rule_based_fallback"
    return {"tier": "Starter", "priority": "P3-Standard"}, "rule_based_fallback"


def contract_agent(client: dict[str, Any], intake: dict[str, str]) -> Path:
    """Stage 2: Generate a Markdown client onboarding agreement in contracts/."""
    CONTRACTS_DIR.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", client.get("company", "client").lower()).strip("_")
    contract_path = CONTRACTS_DIR / f"{client.get('client_id')}_{slug}_agreement.md"

    content = (
        f"# Client Onboarding Agreement: {client.get('company')}\n\n"
        f"- **Client ID:** {client.get('client_id')}\n"
        f"- **Primary Contact:** {client.get('contact_name')} ({client.get('contact_email')})\n"
        f"- **Service Tier:** {intake.get('tier')} ({intake.get('priority')})\n"
        f"- **Package:** {client.get('package')}\n"
        f"- **Contract Value:** ${float(client.get('contract_value_usd', 0)):,.2f} USD\n"
        f"- **Generated (UTC):** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}\n\n"
        f"## Scope of Work\n"
        f"{client.get('scope')}\n\n"
        f"## Acceptance\n"
        f"This agreement is automatically generated upon intake and activated upon payment verification.\n"
    )
    contract_path.write_text(content, encoding="utf-8")
    return contract_path


def payment_verification_agent(client: dict[str, Any]) -> dict[str, Any]:
    """Stage 3: Verify simulated payment webhook payload."""
    webhook = client.get("payment_webhook", {})
    expected = float(client.get("contract_value_usd", 0))
    paid = float(webhook.get("amount_usd", 0))
    status = webhook.get("status", "unknown").lower()
    verified = status == "succeeded" and paid >= expected

    return {
        "verified": verified,
        "status": status,
        "transaction_id": webhook.get("transaction_id", "N/A"),
        "amount_usd": paid,
    }


def slack_ops_agent(
    client: dict[str, Any], intake: dict[str, str], payment: dict[str, Any]
) -> None:
    """Stage 4: Post or preview Slack channel creation & kickoff alert."""
    channel_slug = re.sub(r"[^a-z0-9]+", "-", client.get("company", "client").lower()).strip("-")
    pay_label = "VERIFIED" if payment["verified"] else f"PENDING ({payment['status']})"
    message = (
        f"[OPS KICKOFF] Created channel #client-{channel_slug}\n"
        f"Client: {client.get('company')} | Tier: {intake.get('tier')} ({intake.get('priority')})\n"
        f"Payment: {pay_label} | Txn: {payment['transaction_id']} (${payment['amount_usd']:,.2f})"
    )

    webhook_url = os.getenv("SLACK_WEBHOOK_URL", "").strip()
    if not webhook_url:
        print("\n--- SLACK OPS PREVIEW ---")
        print(message)
        print("-------------------------")
        return

    try:
        body = json.dumps({"text": message}).encode("utf-8")
        req = urllib.request.Request(
            webhook_url, data=body, headers={"Content-Type": "application/json"}, method="POST"
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            print(f"[OK] Slack Ops alert sent (HTTP {resp.status}).")
    except urllib.error.URLError as exc:
        print(f"[WARN] Slack webhook failed ({exc}). Preview:\n{message}")


def executive_digest_agent(records: list[dict[str, Any]]) -> Path:
    """Stage 5: Compile weekly automated summary into executive_digest.md."""
    total_contracted = sum(float(r["client"].get("contract_value_usd", 0)) for r in records)
    verified_revenue = sum(
        float(r["payment"]["amount_usd"]) for r in records if r["payment"]["verified"]
    )

    rows = "\n".join(
        f"| {r['client']['client_id']} | {r['client']['company']} | {r['intake']['tier']} | "
        f"${float(r['client']['contract_value_usd']):,.2f} | "
        f"{'Verified' if r['payment']['verified'] else 'Pending'} | "
        f"`{r['contract_path'].name}` |"
        for r in records
    )

    digest = (
        "# Weekly Executive Operations Digest\n\n"
        f"- **Generated (UTC):** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}\n"
        f"- **Clients Onboarded:** {len(records)}\n"
        f"- **Total Contracted Value:** ${total_contracted:,.2f} USD\n"
        f"- **Verified Collected Revenue:** ${verified_revenue:,.2f} USD\n\n"
        "## Onboarding Summary\n\n"
        "| Client ID | Company | Tier | Value | Payment | Contract |\n"
        "| :--- | :--- | :--- | :--- | :--- | :--- |\n"
        f"{rows}\n"
    )
    DIGEST_FILE.write_text(digest, encoding="utf-8")
    return DIGEST_FILE


def main() -> None:
    """Run the 5-stage multi-agent enterprise operations pipeline."""
    with INPUT_CLIENTS_FILE.open("r", encoding="utf-8") as f:
        clients = json.load(f)

    print(f"Loaded {len(clients)} client onboarding requests.")
    records: list[dict[str, Any]] = []

    for client in clients:
        intake, source = intake_agent(client)
        contract_path = contract_agent(client, intake)
        payment = payment_verification_agent(client)
        slack_ops_agent(client, intake, payment)

        records.append(
            {
                "client": client,
                "intake": intake,
                "source": source,
                "contract_path": contract_path,
                "payment": payment,
            }
        )

    digest_path = executive_digest_agent(records)
    print(f"\n[DONE] Generated {len(records)} contracts in contracts/ and {digest_path.name}.")


if __name__ == "__main__":
    main()
