# AI Automation & Agent Building Internship Portfolio

**Repository:** [bala4kx/ai-automation](https://github.com/bala4kx/ai-automation)  
**Program:** Datheon AI Automation & Agent Building Internship

This repository contains 4 end-to-end AI automation and multi-agent workflow projects. Every project includes a zero-dependency Python 3 implementation (standard library only), sample datasets, generated outputs, a reference Make.com scenario blueprint (`make_blueprint.json`), and a deterministic rule-based fallback so every script runs out-of-the-box even without API keys.

## Projects Overview

| Task | Project | Main Script | Key Inputs & Outputs | Demo Recording |
| :--- | :--- | :--- | :--- | :--- |
| **Task 1** | Multi-Source Lead Routing & AI Qualification | [`lead_router.py`](lead_router.py) | `sample_leads.json` → Slack alert preview | `[Add Demo Link]` |
| **Task 2** | Autonomous Customer Support & Intelligent Email Triage | [`email_triage.py`](email_triage.py) | `sample_emails.json`, `support_kb.csv` → `drafted_replies.json` | `[Add Demo Link]` |
| **Task 3** | AI Vision Invoice Scanner & Accounting Sync | [`invoice_scanner.py`](invoice_scanner.py) | `sample_invoices.json` → `invoice_log.csv` | `[Add Demo Link]` |
| **Task 4 (Capstone)** | End-to-End Multi-Agent Enterprise Operations System | [`capstone_ops.py`](capstone_ops.py) | `sample_clients.json` → `executive_digest.md` | `[Add Demo Link]` |

## Tech Stack

- **Language:** Python 3.12+ (standard library only—no `pip install` required)
- **LLM & Vision APIs:** OpenAI (`gpt-4o-mini`) & Google Gemini (`gemini-2.0-flash`) via REST, with automatic rule-based fallback
- **Workflow Orchestration:** Make.com reference blueprint (`make_blueprint.json`)
- **Integrations & Outputs:** CSV/JSON CRM & accounting logs, Markdown contract generation, Slack webhook alerts (with terminal preview fallback)

## Quick Start (Run Locally)

```powershell
# Task 1: Lead Routing
python lead_router.py

# Task 2: Email Triage
python email_triage.py

# Task 3: Invoice Scanner
python invoice_scanner.py

# Task 4: Capstone Multi-Agent Ops
python capstone_ops.py
