"""
File parsers — extracts raw transaction DataFrames from PDF or Excel bank statements.
Supports digital (non-scanned) PDFs and all major Excel formats.
"""

import re

import pandas as pd
import pdfplumber

from app.normalizer import find_header_row, detect_columns


def parse_pdf(file_path: str) -> pd.DataFrame:
    """
    Extract a transaction table from a digital (text-based) PDF.
    Raises ValueError if no tables are found (e.g., scanned PDF).
    """
    all_rows: list[list] = []

    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            # Try strict line-based extraction first, fall back to heuristic
            tables = page.extract_tables({
                "vertical_strategy": "lines",
                "horizontal_strategy": "lines",
            }) or page.extract_tables()

            for table in tables:
                for row in table:
                    if row and any(cell for cell in row if cell):
                        all_rows.append(row)

    if not all_rows:
        # Fallback: try line-by-line text extraction
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    for line in text.split("\n"):
                        cells = line.split()
                        if cells:
                            all_rows.append(cells)

    if not all_rows:
        raise ValueError(
            "No tables found in the PDF. "
            "The file may be scanned/image-based — please use a digital bank statement."
        )

    # Locate header row within first 50 rows — require whole-word "date" to avoid
    # matching "updated", "validated", etc. from account-info sections
    header_idx = 0
    for i, row in enumerate(all_rows[:50]):
        text = " ".join(str(c).lower() for c in row if c)
        has_date = bool(re.search(r"\bdate\b", text))
        has_amount = any(kw in text for kw in ("narration", "particulars", "debit", "withdrawal", "credit", "amount"))
        if has_date and has_amount:
            header_idx = i
            break

    headers = [
        str(c).strip() if c else f"col_{j}"
        for j, c in enumerate(all_rows[header_idx])
    ]
    data = all_rows[header_idx + 1:]

    # Normalize all rows to the same width
    n = len(headers)
    data = [row[:n] + [None] * max(0, n - len(row)) for row in data]

    return pd.DataFrame(data, columns=headers)


def parse_excel(file_path: str) -> pd.DataFrame:
    """
    Extract a transaction table from an Excel workbook.
    Automatically selects the sheet most likely to contain statement data,
    and detects the header row within that sheet.
    """
    xl = pd.ExcelFile(file_path)
    best_df: pd.DataFrame | None = None
    best_score = -1

    for sheet in xl.sheet_names:
        df_raw = pd.read_excel(file_path, sheet_name=sheet, header=None)
        hr = find_header_row(df_raw)
        df = pd.read_excel(file_path, sheet_name=sheet, header=hr)
        df.columns = [str(c).strip() for c in df.columns]

        col_map = detect_columns(df)
        score = sum(1 for k in ("date", "debit", "credit") if k in col_map)
        if score > best_score:
            best_score = score
            best_df = df

    if best_df is None or best_score == 0:
        raise ValueError(
            "Could not find a transaction sheet in the workbook. "
            "Ensure the file is a valid bank statement export."
        )

    return best_df
