# Task 4 (Capstone): End-to-End Multi-Agent Enterprise Operations System

A 5-stage multi-agent enterprise operations pipeline built for **Task 4 (Capstone)** of the AI Automation & Agent Building internship. It orchestrates client intake classification, automated contract generation, payment webhook verification, Slack channel kickoff alerts, and weekly executive digest reporting.

## Multi-Agent Architecture

```text
Client Intake (sample_clients.json)
        │
        ▼
[1] Intake Agent (OpenAI / Gemini / Fallback)
        │
        ▼
[2] Contract Agent ──► contracts/*.md
        │
        ▼
[3] Payment Verification Agent (Webhook Status & Amount)
        │
        ▼
[4] Slack Ops Agent ──► Slack Channel & Kickoff Alert
        │
        ▼
[5] Executive Digest Agent ──► executive_digest.md
```

- `capstone_ops.py`: Main 5-stage Python orchestrator (standard library only—no `pip install` required).
- `sample_clients.json`: 3 realistic enterprise client onboarding payloads with payment webhook data.
- `make_blueprint.json`: Reference Make.com multi-agent scenario schema.
- `contracts/`: Auto-generated Markdown client onboarding agreements.
- `executive_digest.md`: Auto-generated weekly executive summary.

## Setup & Run Instructions

1. **Navigate to the project folder:**
   ```bash
   cd task-4-capstone-ops
   ```

2. **(Optional) Set environment variables:**
   If no API key is set, `capstone_ops.py` automatically uses its rule-based fallback mode.
   ```powershell
   $env:OPENAI_API_KEY="sk-..."
   # or
   $env:GEMINI_API_KEY="AIza..."
   # Optional Slack webhook
   $env:SLACK_WEBHOOK_URL="https://hooks.slack.com/services/..."
   ```

3. **Run the capstone pipeline:**
   ```bash
   python capstone_ops.py
   ```

## Environment Variables

| Variable | Required | Description |
| :--- | :--- | :--- |
| `OPENAI_API_KEY` | No | OpenAI API key for Intake Agent classification. |
| `OPENAI_MODEL` | No | OpenAI model name (defaults to `gpt-4o-mini`). |
| `GEMINI_API_KEY` | No | Google Gemini API key (used if `OPENAI_API_KEY` is unset). |
| `GEMINI_MODEL` | No | Gemini model name (defaults to `gemini-2.0-flash`). |
| `SLACK_WEBHOOK_URL` | No | Incoming Slack webhook URL; prints a terminal preview if unset. |

## Demo Screen-Recording

- **Demo Video Link:** `[Add your Loom / Google Drive / YouTube screen-recording link here]`
