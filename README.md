# Task 3: AI Vision Invoice Scanner & Accounting Sync

An automated invoice scanning and accounting sync pipeline built for **Task 3** of the AI Automation & Agent Building internship. It reads receipt/invoice payloads, extracts structured accounting fields (`vendor`, `invoice_date`, `invoice_number`, `line_items`, `tax_amount`, `total_amount`) using OpenAI or Gemini Vision/LLM APIs (with a deterministic rule-based fallback), and logs every invoice to `invoice_log.csv` (representing Google Sheets).

## Workflow Architecture

```text
Google Drive / Gmail Watch PDF (sample_invoices.json)
        │
        ▼
OpenAI / Gemini Vision Extract
        │
        ▼
Parse JSON (vendor, date, number, line_items, tax, total)
        │
        ▼
Google Sheets Add Row (invoice_log.csv)
```

- `invoice_scanner.py`: Main Python script (standard library only—no `pip install` required).
- `sample_invoices.json`: 3 realistic business invoices (AWS cloud hosting, Figma SaaS, Dell workstation hardware).
- `make_blueprint.json`: Reference Make.com scenario schema (`Google Drive / Gmail Watch PDF` → `OpenAI/Gemini Vision Extract` → `Parse JSON` → `Google Sheets Add Row`).
- `invoice_log.csv`: Auto-generated accounting log created when `invoice_scanner.py` runs.

## Setup & Run Instructions

1. **Navigate to the project folder:**
   ```bash
   cd task-3-invoice-scanner
   ```

2. **(Optional) Set environment variables:**
   If no API key is set, `invoice_scanner.py` automatically uses its rule-based fallback mode.
   ```powershell
   $env:OPENAI_API_KEY="sk-..."
   # or
   $env:GEMINI_API_KEY="AIza..."
   ```

3. **Run the invoice scanner:**
   ```bash
   python invoice_scanner.py
   ```

## Environment Variables

| Variable | Required | Description |
| :--- | :--- | :--- |
| `OPENAI_API_KEY` | No | OpenAI API key for GPT-based invoice extraction. |
| `OPENAI_MODEL` | No | OpenAI model name (defaults to `gpt-4o-mini`). |
| `GEMINI_API_KEY` | No | Google Gemini API key (used if `OPENAI_API_KEY` is unset). |
| `GEMINI_MODEL` | No | Gemini model name (defaults to `gemini-2.0-flash`). |

## Demo Screen-Recording

- **Demo Video Link:** `[Add your Loom / Google Drive / YouTube screen-recording link here]`
