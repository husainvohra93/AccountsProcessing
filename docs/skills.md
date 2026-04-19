# Skills & Capabilities — Bank Statement Processor
**F VOHRA & CO. · Chartered Accountants**

---

## 1. File Parsing

### PDF Parsing (`app/parser.py · parse_pdf`)
- Uses **pdfplumber** to extract tables from digital PDFs
- Tries strict line-based extraction first; falls back to heuristic table detection
- Automatically identifies the header row by scanning for date/debit/credit keywords
- Normalises rows to a uniform column count across multi-page statements
- Raises a clear error for scanned/image PDFs

### Excel Parsing (`app/parser.py · parse_excel`)
- Uses **pandas** to read `.xlsx`, `.xls`, `.xlsm` workbooks
- Evaluates every sheet and scores them by how many standard columns are present
- Selects the sheet with the best match (handles workbooks with info sheets, pivot sheets, etc.)
- Detects the header row within the selected sheet

---

## 2. Column Detection (`app/normalizer.py · detect_columns`)

Maps any bank's proprietary column names to a standard set using substring matching:

| Standard Field | Examples Matched |
|---------------|-----------------|
| `date`        | "Tran Date", "Value Date", "Transaction Date", "Posting Date" |
| `description` | "Narration", "Particulars", "Remarks", "Chq/Ref Number", "Mode" |
| `debit`       | "Withdrawal Amt", "Dr Amount", "Debit(Dr)", "Amount Debited" |
| `credit`      | "Deposit Amt", "Cr Amount", "Credit(Cr)", "Amount Credited" |
| `balance`     | "Closing Balance", "Available Balance", "Running Balance" |
| `cheque`      | "Cheque No", "Chq No", "Ref No", "Reference No" |

---

## 3. Data Normalisation (`app/normalizer.py`)

- **Date parsing**: Tries 14 date formats including `dd/mm/yyyy`, `dd-Mon-yy`, `dd.mm.yyyy`, ISO
- **Amount cleaning**: Strips `₹`, `Rs`, commas, spaces; converts to `float`; ignores zero/blank values
- **Cheque extraction**: Reads from a dedicated column if present; Claude supplements from description
- Skips rows with no valid date or no valid amount (handles summary rows, blank rows, headers)

---

## 4. AI Categorisation (`app/categorizer.py`)

- **Model**: `claude-sonnet-4-6` via the Anthropic Python SDK
- **Batching**: Processes up to 100 transactions per API call to stay within token limits
- **Prompt engineering**: System prompt includes Indian banking context clues (NACH, UPI, CLG, INT, etc.) and the full category taxonomy
- **Cheque/ref extraction**: Claude also extracts cheque/reference numbers embedded in descriptions
- **Fault tolerance**: Falls back to "Others" if the API response cannot be parsed
- **Optional callback**: Accepts a `progress_callback(current, total)` for UI progress updates

---

## 5. Excel Generation (`app/output.py`)

- Uses **openpyxl** for fine-grained cell styling
- Three-sheet workbook: **Summary** → **Credit** → **Debit**
- Per-sheet features:
  - Alternating row shading for readability
  - Right-aligned, comma-formatted amounts
  - Bold, colour-coded grand total row
  - Auto-filter on all columns
  - Frozen header row
  - Column widths optimised for content
- Summary sheet: company banner, overall totals, category-wise breakdowns with navy/green/red section headers

---

## 6. Web Application (`app/main.py`)

- **Framework**: FastAPI
- **File handling**: Streams upload to a temp file, processes synchronously, returns JSON stats + download token
- **Download**: Serves the generated Excel as a file download with a safe filename
- **Security**: Path-traversal guard on download endpoint; API key from environment only
- **Static files**: CSS/JS served from `/static/`; HTML via Jinja2 templates

---

## 7. CLI (`bank_agent.py`)

- Standalone script that imports from `app/` modules
- Arguments: `input` (required), `-o/--output` (optional output path)
- Prints formatted summary (credit total, debit total, net balance) to stdout
- Suitable for batch processing or scripted pipelines
