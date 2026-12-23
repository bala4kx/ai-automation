# Task 1: Multi-Source Lead Routing & Instant AI Qualification

An automated B2B lead qualification and routing pipeline built for **Task 1** of the AI Automation & Agent Building internship. It ingests inbound leads, scores them with an LLM (OpenAI or Gemini) or a built-in rule-based fallback, logs every qualified lead to `leads_tracker.csv` (representing an Airtable CRM), and dispatches formatted Slack alerts.

## Workflow Architecture

```text
Google Form / Sheets (sample_leads.json)
        │
        ▼
OpenAI / Gemini API (or Rule-Based Fallback)
        │
        ▼
Parse Structured JSON (score, priority, talking_points)
        │
        ├──► Airtable CRM (leads_tracker.csv)
        └──► Slack Sales Channel (SLACK_WEBHOOK_URL / Terminal Preview)
```

- `lead_router.py`: Main Python pipeline (uses only the Python standard library—no `pip install` required).
- `sample_leads.json`: 3 realistic B2B leads (Hot, Warm, and Cold).
- `make_blueprint.json`: Reference Make.com scenario schema (`Google Form / Sheets` → `OpenAI / Gemini` → `Parse JSON` → `Airtable` → `Slack`).
- `leads_tracker.csv`: Auto-generated CRM log created when `lead_router.py` runs.

## Setup & Run Instructions

1. **Clone or open the project folder:**
   ```bash
   cd task-1-lead-routing
   ```

2. **(Optional) Configure environment variables:**
   If no API key is provided, `lead_router.py` automatically uses its deterministic rule-based fallback mode.
   ```bash
   # PowerShell
   $env:OPENAI_API_KEY="sk-..."
   # or
   $env:GEMINI_API_KEY="AIza..."
   # Optional Slack webhook
   $env:SLACK_WEBHOOK_URL="https://hooks.slack.com/services/..."
   ```

3. **Run the pipeline:**
   ```bash
   python lead_router.py
   ```

4. **Inspect the output:**
   - Terminal prints the Slack alert previews (or webhook confirmation).
   - `leads_tracker.csv` is created/appended with timestamps, scores, priorities, and talking points.

## Environment Variables

| Variable | Required | Description |
| :--- | :--- | :--- |
| `OPENAI_API_KEY` | No | OpenAI API key for GPT-based lead qualification. |
| `OPENAI_MODEL` | No | OpenAI model name (defaults to `gpt-4o-mini`). |
| `GEMINI_API_KEY` | No | Google Gemini API key (used if `OPENAI_API_KEY` is unset). |
| `GEMINI_MODEL` | No | Gemini model name (defaults to `gemini-2.0-flash`). |
| `SLACK_WEBHOOK_URL` | No | Incoming Slack webhook URL; prints a terminal preview if unset. |

## Demo Screen-Recording

- **Demo Video Link:** `[Add your Loom / Google Drive / YouTube screen-recording link here]`
