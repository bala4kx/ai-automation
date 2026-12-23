# Task 2: Autonomous Customer Support & Intelligent Email Triage

An automated customer support triage pipeline built for **Task 2** of the AI Automation & Agent Building internship. It ingests incoming customer emails, classifies `sentiment`, `urgency`, and `category` using OpenAI or Gemini (with a deterministic rule-based fallback), matches the best standard answer from `support_kb.csv`, drafts polite replies to `drafted_replies.json`, and sends/previews Slack alerts for `High` urgency tickets.

## Workflow Architecture

```text
Gmail Watch Emails (sample_emails.json)
        │
        ▼
OpenAI / Gemini Classify (sentiment, urgency, category)
        │
        ▼
Router
  ├──► Knowledge Base (support_kb.csv) ──► Gmail Create Draft (drafted_replies.json)
  └──► [If Urgency == High] ─────────────► Slack Alert (SLACK_WEBHOOK_URL / Preview)
```

- `email_triage.py`: Main Python script (standard library only—no `pip install` required).
- `sample_emails.json`: 3 realistic customer emails (1 urgent billing issue, 1 technical bug, 1 general question).
- `support_kb.csv`: 6 FAQ rows (`Category`, `Question`, `Standard_Answer`).
- `make_blueprint.json`: Reference Make.com scenario schema (`Gmail Watch Emails` → `OpenAI/Gemini Classify` → `Router` → `Knowledge Base` → `Gmail Create Draft` / `Slack Alert`).
- `drafted_replies.json`: Auto-generated output containing classifications, matched KB questions, and drafted replies.

## Setup & Run Instructions

1. **Navigate to the project folder:**
   ```bash
   cd task-2-email-triage
   ```

2. **(Optional) Set environment variables:**
   If no API key is set, `email_triage.py` automatically uses its rule-based fallback mode.
   ```powershell
   $env:OPENAI_API_KEY="sk-..."
   # or
   $env:GEMINI_API_KEY="AIza..."
   # Optional Slack webhook for High-urgency alerts
   $env:SLACK_WEBHOOK_URL="https://hooks.slack.com/services/..."
   ```

3. **Run the triage pipeline:**
   ```bash
   python email_triage.py
   ```

## Environment Variables

| Variable | Required | Description |
| :--- | :--- | :--- |
| `OPENAI_API_KEY` | No | OpenAI API key for GPT-based email classification. |
| `OPENAI_MODEL` | No | OpenAI model name (defaults to `gpt-4o-mini`). |
| `GEMINI_API_KEY` | No | Google Gemini API key (used if `OPENAI_API_KEY` is unset). |
| `GEMINI_MODEL` | No | Gemini model name (defaults to `gemini-2.0-flash`). |
| `SLACK_WEBHOOK_URL` | No | Incoming Slack webhook URL for High-urgency alerts; prints a terminal preview if unset. |

## Demo Screen-Recording

- **Demo Video Link:** `[Add your Loom / Google Drive / YouTube screen-recording link here]`
