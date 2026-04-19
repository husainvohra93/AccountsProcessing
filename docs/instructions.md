# Instructions — Bank Statement Processor
**F VOHRA & CO. · Chartered Accountants**

---

## 1. Prerequisites

- **Python 3.11+** (check with `python --version`)
- **pip** package manager
- An **Anthropic API key** — obtain from https://console.anthropic.com

---

## 2. Installation

```bash
# 1. Navigate to the project directory
cd d:/AI/Claude_Projects/AccountsProcessing

# 2. (Recommended) Create a virtual environment
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt
```

---

## 3. Configuration

Set your Anthropic API key as an environment variable:

```bash
# Windows (Command Prompt — current session)
set ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxx

# Windows (PowerShell — current session)
$env:ANTHROPIC_API_KEY = "sk-ant-xxxxxxxxxxxx"

# macOS / Linux
export ANTHROPIC_API_KEY="sk-ant-xxxxxxxxxxxx"
```

To make it permanent on Windows, add it via **System Properties → Environment Variables**.

---

## 4. Running the Web Application

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open your browser at: **http://localhost:8000**

You will see the F VOHRA & CO. Bank Statement Processor interface.

### Using the UI

1. **Drag & drop** your bank statement (PDF or Excel) onto the upload area, or click to browse.
2. Click **Process Statement** — the system will:
   - Extract all transactions from the file
   - Send them to Claude AI for categorisation
   - Generate the summary Excel workbook
3. Review the **summary statistics** (total credits, debits, net balance).
4. Click **Download Bank Summary (Excel)** to save the file.

---

## 5. Running via Command Line (CLI)

```bash
# Basic usage
python bank_agent.py "path/to/statement.pdf"

# With a custom output filename
python bank_agent.py "HDFC_Apr2025.xlsx" -o "HDFC_Apr2025_Summary.xlsx"
```

Sample output:

```
Reading: HDFC_Apr2025.xlsx
Parsed 143 raw rows.
Extracted 118 transactions (42 credits, 76 debits).
Categorizing with Claude AI…
  Categorizing transactions 1–100 of 118…
  Categorizing transactions 101–118 of 118…
Writing summary to: HDFC_Apr2025_Summary.xlsx

────────────────────────────────────────────
  Total Credits : ₹     5,42,300.00
  Total Debits  : ₹     3,98,750.00
  Net Balance   : ₹     1,43,550.00
────────────────────────────────────────────
  Saved → HDFC_Apr2025_Summary.xlsx
```

---

## 6. Output Excel Structure

### Sheet 1 — Summary
- Company banner (F VOHRA & CO.)
- Overall totals: Total Credits, Total Debits, Net Balance
- Transaction counts
- Category-wise breakdown for Credits and Debits

### Sheet 2 — Credit
| Column | Description |
|--------|-------------|
| Sr No. | Serial number |
| Date | Transaction date (dd/mm/yyyy) |
| Transaction Remarks | Original bank description |
| Cheque / Ref No. | Cheque or reference number if applicable |
| Amount (₹) | Credit amount |
| Comments | AI-assigned category (e.g., Salary, Dividend) |

### Sheet 3 — Debit
Same columns as Credit sheet, for debit transactions.

---

## 7. Supported Banks

The system automatically detects column formats for:

| Bank | Format Notes |
|------|-------------|
| SBI | Date · Description · Ref/Chq · Debit · Credit · Balance |
| HDFC | Date · Narration · Value Dt · Debit Amt · Credit Amt · Chq/Ref · Balance |
| ICICI | Date · Mode · Particulars · Deposits · Withdrawals · Balance |
| Axis | Tran Date · Chq No · Particulars · Debit · Credit · Balance |
| Kotak | Transaction Date · Description · Cheque Number · Debit · Credit · Balance |
| PNB | Date · Narration · Cheque No · Debit · Credit · Balance |
| BOB | Date · Particulars · Chq No · Debit · Credit · Balance |

Any other bank that exports a standard tabular statement (PDF or Excel) will also work.

---

## 8. Troubleshooting

| Problem | Solution |
|---------|----------|
| "No tables found in PDF" | The PDF is scanned/image-based. Download the digital statement from your bank's net banking portal. |
| "Could not detect date column" | The file may have extra header rows. Open in Excel, remove bank address/account info above the transaction table, save and retry. |
| "ANTHROPIC_API_KEY is not set" | Set the environment variable as described in Section 3. |
| Very slow processing | Large statements (500+ transactions) may take 2–3 minutes due to AI batching. This is normal. |
| Password-protected Excel | Open the file, remove the password (File → Info → Protect Workbook), save, and retry. |

---

## 9. Project Structure

```
AccountsProcessing/
├── bank_agent.py          # CLI entry point
├── requirements.txt       # Python dependencies
│
├── app/
│   ├── main.py            # FastAPI web application
│   ├── parser.py          # PDF and Excel parsers
│   ├── normalizer.py      # Column detection & transaction normalisation
│   ├── categorizer.py     # Claude AI categorisation
│   └── output.py          # Excel workbook generation
│
├── templates/
│   └── index.html         # Web UI template
│
├── static/
│   ├── style.css          # Professional styling
│   └── script.js          # Upload/download interaction
│
├── docs/
│   ├── requirements.md    # Functional & non-functional requirements
│   ├── skills.md          # Technical capabilities documentation
│   └── instructions.md    # This file — setup and usage guide
│
└── temp_outputs/          # Auto-created; stores generated Excels temporarily
```
