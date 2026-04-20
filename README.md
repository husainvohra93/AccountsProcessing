# Bank Statement Processor

**F VOHRA & CO. · Chartered Accountants**

An AI-powered agentic application that reads Indian bank statements (PDF or Excel), categorises every transaction using Claude AI, and produces a professionally formatted Excel summary — automatically.

---

## Table of Contents

1. [Overview](#overview)
2. [Features](#features)
3. [High-Level Design (HLD)](#high-level-design-hld)
4. [Low-Level Design (LLD)](#low-level-design-lld)
5. [Project Structure](#project-structure)
6. [Setup & Installation](#setup--installation)
7. [Running the Application](#running-the-application)
8. [Output Format](#output-format)
9. [Supported Banks](#supported-banks)
10. [Configuration](#configuration)
11. [CLI Usage](#cli-usage)

---

## Overview

Indian CA firms spend significant time manually classifying bank transactions — identifying whether a debit was rent, an EMI, a mutual fund SIP, income tax, or a utility bill. This application automates that entirely.

Upload a bank statement → Claude AI analyses and categorises every transaction → Download a clean, formatted Excel workbook with separate Credit and Debit sheets, category breakdowns, and totals.

---

## Features

- **Multi-format input** — PDF (digital) and Excel (.xlsx, .xls, .xlsm)
- **Multi-bank support** — SBI, HDFC, ICICI, Axis, Kotak, PNB, BOB, and any standard tabular statement
- **AI categorisation** — Claude AI assigns nature-of-transaction comments (Salary, Rent, MF SIP, LIC, etc.) using Indian banking context
- **Agentic architecture** — Claude orchestrates the full pipeline via tool use; docs drive the agent's behaviour
- **Professional Excel output** — 3-sheet workbook (Summary, Credit, Debit) with totals, filters, and formatting
- **Web UI** — Drag-and-drop upload, live progress steps, stats preview, one-click download
- **CLI** — Scriptable command-line interface for batch processing
- **Config-driven** — All settings (API key, port, model) managed via `.env`

---

## High-Level Design (HLD)

```
┌─────────────────────────────────────────────────────────────────┐
│                        USER INTERFACE                           │
│                                                                 │
│   Browser (Upload UI)              CLI (bank_agent.py)          │
│   localhost:8502                   python bank_agent.py         │
└──────────────────────┬──────────────────────┬───────────────────┘
                       │  HTTP POST /process  │  direct call
                       ▼                      ▼
┌─────────────────────────────────────────────────────────────────┐
│                      FASTAPI APPLICATION                        │
│                        app/main.py                              │
│                                                                 │
│   • Accepts file upload (PDF / Excel)                           │
│   • Validates file type and size                                │
│   • Spawns BankStatementAgent per request                       │
│   • Returns JSON stats + download token                         │
└──────────────────────────────┬──────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                    BANK STATEMENT AGENT                         │
│                       app/agent.py                              │
│                                                                 │
│   Claude (claude-sonnet-4-6) orchestrates via tool use          │
│                                                                 │
│   System Prompt ◄── context.py ◄── docs/requirements.md        │
│                                     docs/skills.md              │
│                                                                 │
│   Agentic Loop:                                                 │
│   Claude → [tool_use] → ToolRegistry → [tool_result] → Claude  │
│                                                                 │
└───────────┬─────────────────┬──────────────────┬───────────────┘
            │                 │                  │
            ▼                 ▼                  ▼
    ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐
    │    PARSE     │  │  CATEGORISE  │  │    GENERATE      │
    │  app/parser  │  │app/categorizer│  │  app/output.py   │
    │app/normalizer│  │              │  │                  │
    │              │  │ Claude AI    │  │ openpyxl         │
    │ pdfplumber   │  │ (batch API)  │  │ 3-sheet workbook │
    │ pandas       │  │              │  │                  │
    └──────────────┘  └──────────────┘  └──────────────────┘
            │                 │                  │
            └─────────────────┴──────────────────┘
                              │
                              ▼
                   ┌──────────────────────┐
                   │  temp_outputs/*.xlsx  │
                   │  (served via GET      │
                   │   /download/{token})  │
                   └──────────────────────┘
```

### Request Flow

```
1. User uploads file via browser or CLI
2. FastAPI saves file to a temp path
3. BankStatementAgent is created with docs-grounded system prompt
4. Claude calls parse_bank_statement tool
5. ToolRegistry parses file, normalises transactions, stores in memory
6. Claude calls categorize_transactions tool
7. ToolRegistry batches transactions → Claude AI assigns categories
8. Claude calls generate_excel_summary tool
9. ToolRegistry generates Excel workbook → saves to temp_outputs/
10. Claude returns natural-language summary (totals, patterns)
11. API returns {filename, stats, summary} to UI
12. User downloads the Excel via GET /download/{filename}
```

---

## Low-Level Design (LLD)

### Module Breakdown

#### `app/context.py` — Agent Context Builder
```
build_system_prompt()
  └── reads docs/requirements.md  → category taxonomy, output spec
  └── reads docs/skills.md        → tool descriptions, capabilities
  └── appends workflow instructions + Indian banking context clues
  └── returns complete system prompt string
```
The agent's intelligence is entirely driven by these docs. Updating `docs/requirements.md` (e.g. adding a new category) immediately changes agent behaviour — no code change required.

---

#### `app/tools.py` — Tool Registry
```
ToolRegistry
  ├── _transactions: list[dict]    # raw, set by parse
  ├── _categorized:  list[dict]    # with categories, set by categorize
  │
  ├── parse_bank_statement(file_path, file_type) → summary dict
  │     └── parser.parse_pdf() or parse_excel()
  │     └── normalizer.normalize_transactions()
  │     └── stores in self._transactions
  │     └── returns {total, credit_count, debit_count, date_range}
  │
  ├── categorize_transactions() → breakdown dict
  │     └── categorizer.categorize_transactions() [batches of 100]
  │     └── stores in self._categorized
  │     └── returns {category_breakdown: {name: {count, total}}}
  │
  └── generate_excel_summary(output_path) → stats dict
        └── output.generate_summary_excel()
        └── returns {credit_total, debit_total, net_balance, filename}
```

> **State design**: Transactions are held in `ToolRegistry` memory — they never flow through the Claude message thread. Claude only sees counts and breakdowns, keeping the context window lean regardless of statement size.

---

#### `app/agent.py` — Agentic Loop
```
BankStatementAgent.process(file_path, file_type)
  │
  ├── Build messages: [{"role": "user", "content": "Process file at X..."}]
  │
  └── Loop (max 10 iterations):
        │
        ├── client.messages.create(system=prompt, tools=TOOL_SCHEMAS, messages)
        │
        ├── stop_reason == "end_turn"
        │     └── extract Claude's text summary → return result dict
        │
        └── stop_reason == "tool_use"
              ├── for each tool_use block:
              │     └── registry.execute(tool_name, inputs) → result
              │     └── capture stats if generate_excel_summary succeeded
              └── append tool_results → continue loop
```

---

#### `app/parser.py` — File Parsers

| Function | Library | Strategy |
|---|---|---|
| `parse_pdf(path)` | pdfplumber | Strict line-based → heuristic fallback; auto-detects header row in first 20 rows |
| `parse_excel(path)` | pandas | Scores each sheet by column match; selects best; auto-detects header row |

---

#### `app/normalizer.py` — Column Detection & Normalisation

```
detect_columns(df)
  └── matches column names against COLUMN_ALIASES dict
  └── maps: date, description, debit, credit, balance, cheque

normalize_transactions(df)
  └── parse_date()    → tries 14 date formats (dd/mm/yyyy, dd-Mon-yy, etc.)
  └── clean_amount()  → strips ₹, Rs, commas → float
  └── returns list of {date, description, amount, type, cheque, category=None}
```

---

#### `app/categorizer.py` — AI Batch Categoriser
```
categorize_transactions(transactions, client)
  └── batches of 100 transactions per API call
  └── system prompt: full category taxonomy + Indian banking clues
  └── Claude returns JSON: [{index, category, cheque_no}, ...]
  └── merges categories back into transaction list
  └── falls back to "Others" on parse failure
```

---

#### `app/output.py` — Excel Generator
```
generate_summary_excel(transactions, output_path)
  ├── Sheet 1: Summary
  │     ├── Company banner (F VOHRA & CO.)
  │     ├── Overall totals: Credits, Debits, Net Balance
  │     └── Category-wise breakdown (green=credit, red=debit)
  │
  ├── Sheet 2: Credit  (sorted by date, green header)
  │     └── Sr No. | Date | Remarks | Cheque/Ref | Amount | Comments
  │
  └── Sheet 3: Debit   (sorted by date, red header)
        └── Sr No. | Date | Remarks | Cheque/Ref | Amount | Comments
```

---

#### `app/main.py` — FastAPI Server

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Serves the upload UI |
| `/process` | POST | Accepts file, runs agent, returns JSON |
| `/download/{filename}` | GET | Streams the generated Excel |

---

### Data Flow (Transaction Object)

```
Raw file
  │
  ▼ parser.py
DataFrame (raw)
  │
  ▼ normalizer.py
[{date: datetime, description: str, amount: float,
  type: "credit"|"debit", cheque: str|None, category: None}]
  │
  ▼ categorizer.py
[{...same..., category: "Salary"|"Rent"|"MF SIP"|...}]
  │
  ▼ output.py
Excel workbook (Summary + Credit + Debit sheets)
```

---

## Project Structure

```
AccountsProcessing/
│
├── .env                    # API key + server config (git-ignored)
├── .env.example            # Template for new setups
├── .gitignore
├── .gitattributes
├── requirements.txt        # Python dependencies
├── run.py                  # Server startup (reads .env)
├── bank_agent.py           # CLI entry point
│
├── app/
│   ├── agent.py            # Agentic loop — Claude orchestrates via tools
│   ├── context.py          # Builds system prompt from docs/
│   ├── tools.py            # Tool schemas + ToolRegistry (shared state)
│   ├── parser.py           # PDF and Excel file parsers
│   ├── normalizer.py       # Column detection, date/amount normalisation
│   ├── categorizer.py      # Claude AI batch categorisation
│   └── output.py           # Excel workbook generation
│
├── templates/
│   └── index.html          # Web UI (drag-drop upload, progress, download)
│
├── static/
│   ├── style.css           # Navy + gold professional theme
│   └── script.js           # Upload flow, progress animation, download
│
├── docs/
│   ├── requirements.md     # Functional requirements + category taxonomy
│   ├── skills.md           # Technical capabilities reference
│   └── instructions.md     # Detailed setup and usage guide
│
└── temp_outputs/           # Auto-created; generated Excels stored here
```

---

## Setup & Installation

### Prerequisites

- Python **3.11+**
- An **Anthropic API key** — [console.anthropic.com](https://console.anthropic.com)

### Install

```bash
# 1. Clone the repo
git clone https://github.com/your-username/AccountsProcessing.git
cd AccountsProcessing

# 2. Create and activate a virtual environment (recommended)
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt
```

### Configure

```bash
# Copy the example env file
cp .env.example .env
```

Edit `.env` and fill in your details:

```env
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxxxxx

# Server
HOST=0.0.0.0
PORT=8502

# App
MAX_FILE_MB=20
CLAUDE_MODEL=claude-sonnet-4-6
```

---

## Running the Application

### Web Application

```bash
python run.py
```

Open **http://localhost:8502** in your browser.

**Steps:**
1. Drag and drop a bank statement (PDF or Excel) onto the upload area
2. Click **Process Statement**
3. Wait while the agent parses, categorises, and generates the summary
4. Review the stats (total credits, debits, net balance)
5. Click **Download Bank Summary (Excel)**

---

### Starting with Uvicorn directly (Terminal)

Use this method to run on a custom port (e.g. 8503) with live reload during development.

**Step 1 — Open a terminal in the project folder**

```
d:\AI\Claude_Projects\AccountsProcessing
```

**Step 2 — Activate the virtual environment**

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Windows (Command Prompt)
.venv\Scripts\activate.bat

# macOS / Linux
source .venv/bin/activate
```

You should see `(.venv)` prefixed to your prompt.

**Step 3 — Confirm your `.env` has a valid API key**

```env
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxxxxx
```

**Step 4 — Start the server**

```bash
uvicorn app.main:app --reload --port 8503
```

| Flag | Purpose |
|---|---|
| `app.main:app` | Python module path → `app/main.py`, FastAPI instance named `app` |
| `--reload` | Auto-restarts the server whenever a `.py` file changes (dev only) |
| `--port 8503` | Binds to port 8503 instead of the default 8000 |

**Step 5 — Open the app**

```
http://127.0.0.1:8503
```

**Expected terminal output on success:**

```
INFO:     Will watch for changes in these directories: [...]
INFO:     Uvicorn running on http://127.0.0.1:8503 (Press CTRL+C to quit)
INFO:     Started reloader process [...] using WatchFiles
INFO:     Started server process [...]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

**Step 6 — Stop the server**

Press **Ctrl+C** in the terminal.

---

### Stopping the Application

```bash
# Find and kill the process on Windows
netstat -ano | findstr :8502
taskkill /F /PID <pid>

# macOS / Linux
lsof -ti:8502 | xargs kill
```

---

## Output Format

The generated Excel has **3 sheets**:

### Sheet 1 — Summary
- Company banner
- Overall totals: Total Credits, Total Debits, Net Balance
- Transaction counts
- Category-wise breakdown for Credits and Debits

### Sheet 2 — Credit
| Column | Description |
|---|---|
| Sr No. | Serial number |
| Date | Transaction date (dd/mm/yyyy) |
| Transaction Remarks | Original bank description |
| Cheque / Ref No. | Cheque or reference number if applicable |
| Amount (₹) | Credit amount |
| Comments | AI-assigned category (e.g., Salary, Dividend) |

### Sheet 3 — Debit
Same columns as Credit, for all debit transactions.

---

## Supported Banks

| Bank | Statement Format |
|---|---|
| SBI | Date · Description · Ref/Chq · Debit · Credit · Balance |
| HDFC | Date · Narration · Value Dt · Debit Amt · Credit Amt · Chq/Ref · Balance |
| ICICI | Date · Mode · Particulars · Deposits · Withdrawals · Balance |
| Axis | Tran Date · Chq No · Particulars · Debit · Credit · Balance |
| Kotak | Transaction Date · Description · Cheque Number · Debit · Credit · Balance |
| PNB | Date · Narration · Cheque No · Debit · Credit · Balance |
| BOB | Date · Particulars · Chq No · Debit · Credit · Balance |

Any other bank that exports a standard tabular statement will also work due to the flexible column detection.

> **Note:** PDFs must be **digital** (text-selectable), not scanned images. Password-protected files must be unlocked before uploading.

---

## Configuration

All configuration is in `.env`:

| Variable | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | *(required)* | Your Anthropic API key |
| `HOST` | `0.0.0.0` | Server bind address |
| `PORT` | `8502` | Server port |
| `MAX_FILE_MB` | `20` | Maximum upload size in MB |
| `CLAUDE_MODEL` | `claude-sonnet-4-6` | Claude model to use |

**Available models:**

| Model | Use case |
|---|---|
| `claude-sonnet-4-6` | Default — best balance of speed and accuracy |
| `claude-opus-4-7` | Highest accuracy for complex statements |
| `claude-haiku-4-5-20251001` | Fastest and most economical |

---

## CLI Usage

```bash
# Basic — output saved to temp_outputs/
python bank_agent.py "HDFC_April2025.pdf"

# With custom output path
python bank_agent.py "SBI_Statement.xlsx" -o "SBI_April2025_Summary.xlsx"
```

Sample output:

```
F VOHRA & CO. — Bank Statement Agent
────────────────────────────────────────────
File   : HDFC_April2025.pdf
Model  : claude-sonnet-4-6
────────────────────────────────────────────
Starting agent...

────────────────────────────────────────────
  Total Credits : ₹      5,42,300.00  (42 txns)
  Total Debits  : ₹      3,98,750.00  (76 txns)
  Net Balance   : ₹      1,43,550.00
────────────────────────────────────────────

Agent summary:
The statement covers April 2025. Salary of ₹1,20,000 was credited on
the 1st. Major debits include home loan EMI (₹45,000), mutual fund SIPs
(₹30,000 across 3 schemes), and LIC premium (₹18,500). Utility payments
and UPI food transactions account for the remaining debits.

  Saved → temp_outputs/a3f9c1d2_summary.xlsx
```
