"""
Excel output generator.
Produces a 3-sheet workbook: Summary | Credit | Debit.
"""

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter


# ── Style constants ────────────────────────────────────────────────────────────

_THIN   = Side(style="thin",   color="CCCCCC")
_MEDIUM = Side(style="medium", color="888888")
_CELL_BORDER  = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_TOTAL_BORDER = Border(left=_MEDIUM, right=_MEDIUM, top=_MEDIUM, bottom=_MEDIUM)

CREDIT_COLOR  = "1A5C2E"  # deep green
DEBIT_COLOR   = "7B1818"  # deep red
HEADER_COLOR  = "1B2A4A"  # navy  (company primary)
GOLD_COLOR    = "C9A84C"  # gold  (company accent)
ALT_ROW_COLOR = "F4F6FB"
TOTAL_ROW_BG  = "FFF9C4"


def _header_cell_style(cell, hex_color: str, font_size: int = 11):
    cell.fill = PatternFill(start_color=hex_color, end_color=hex_color, fill_type="solid")
    cell.font = Font(bold=True, color="FFFFFF", size=font_size)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    cell.border = _CELL_BORDER


def _apply_row_header(ws, row_num: int, hex_color: str, font_size: int = 11):
    for cell in ws[row_num]:
        _header_cell_style(cell, hex_color, font_size)


# ── Transaction sheets ────────────────────────────────────────────────────────

def write_transaction_sheet(ws, transactions: list[dict], sheet_type: str) -> float:
    """Populate a Credit or Debit worksheet. Returns the grand total."""
    headers = ["Sr No.", "Date", "Transaction Remarks", "Cheque / Ref No.", "Amount (₹)", "Comments"]
    ws.append(headers)
    color = CREDIT_COLOR if sheet_type == "credit" else DEBIT_COLOR
    _apply_row_header(ws, 1, color)
    ws.row_dimensions[1].height = 24

    col_widths = {"A": 8, "B": 14, "C": 54, "D": 18, "E": 16, "F": 32}
    for col, width in col_widths.items():
        ws.column_dimensions[col].width = width

    alt_fill = PatternFill(start_color=ALT_ROW_COLOR, end_color=ALT_ROW_COLOR, fill_type="solid")
    total = 0.0

    for i, txn in enumerate(transactions, 1):
        ws.append([
            i,
            txn["date"].strftime("%d/%m/%Y"),
            txn["description"],
            txn["cheque"] or "",
            txn["amount"],
            txn.get("comment") or txn.get("category") or "Others",
        ])
        total += txn["amount"]

        row_cells = list(ws[i + 1])
        for j, cell in enumerate(row_cells, 1):
            cell.border = _CELL_BORDER
            cell.alignment = Alignment(vertical="center", wrap_text=(j == 3))
            if i % 2 == 0:
                cell.fill = alt_fill
        # Right-align amount
        amt_cell = row_cells[4]
        amt_cell.number_format = "#,##0.00"
        amt_cell.alignment = Alignment(horizontal="right", vertical="center")

    # Total row
    tr = len(transactions) + 2
    ws.cell(tr, 4).value = "TOTAL"
    ws.cell(tr, 5).value = total
    ws.cell(tr, 5).number_format = "#,##0.00"
    ws.cell(tr, 5).alignment = Alignment(horizontal="right", vertical="center")

    total_font = Font(bold=True, size=11)
    total_fill = PatternFill(start_color=TOTAL_ROW_BG, end_color=TOTAL_ROW_BG, fill_type="solid")
    for c in range(1, 7):
        cell = ws.cell(tr, c)
        cell.font = total_font
        cell.fill = total_fill
        cell.border = _TOTAL_BORDER
    ws.row_dimensions[tr].height = 20

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:F{len(transactions) + 1}"
    return total


# ── Summary sheet ─────────────────────────────────────────────────────────────

def write_summary_sheet(
    ws,
    credits: list[dict],
    debits: list[dict],
    credit_total: float,
    debit_total: float,
):
    """Populate the high-level Summary sheet with totals and category breakdowns."""
    ws.column_dimensions["A"].width = 40
    ws.column_dimensions["B"].width = 22

    navy_fill  = PatternFill(start_color=HEADER_COLOR, end_color=HEADER_COLOR, fill_type="solid")
    gold_fill  = PatternFill(start_color=GOLD_COLOR,   end_color=GOLD_COLOR,   fill_type="solid")
    green_fill = PatternFill(start_color=CREDIT_COLOR, end_color=CREDIT_COLOR, fill_type="solid")
    red_fill   = PatternFill(start_color=DEBIT_COLOR,  end_color=DEBIT_COLOR,  fill_type="solid")

    def _section(label: str, fill):
        ws.append([label, ""])
        r = ws.max_row
        ws.merge_cells(f"A{r}:B{r}")
        cell = ws.cell(r, 1)
        cell.fill = fill
        cell.font = Font(bold=True, color="FFFFFF", size=11)
        cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        ws.row_dimensions[r].height = 22

    def _data(label, value, fmt="#,##0.00", bold=False):
        ws.append([label, value])
        r = ws.max_row
        a, b = ws.cell(r, 1), ws.cell(r, 2)
        if bold:
            a.font = Font(bold=True)
            b.font = Font(bold=True)
        if isinstance(value, (int, float)):
            b.number_format = fmt
            b.alignment = Alignment(horizontal="right")

    # ── Company banner
    ws.append(["F VOHRA & CO.", ""])
    ws.merge_cells("A1:B1")
    ws["A1"].font = Font(bold=True, size=16, color=HEADER_COLOR)
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 32

    ws.append(["CHARTERED ACCOUNTANTS", ""])
    ws.merge_cells("A2:B2")
    ws["A2"].font = Font(bold=True, size=10, color="888888", italic=True)
    ws["A2"].alignment = Alignment(horizontal="center")

    ws.append(["BANK STATEMENT SUMMARY", ""])
    ws.merge_cells("A3:B3")
    ws["A3"].fill = navy_fill
    ws["A3"].font = Font(bold=True, size=13, color="FFFFFF")
    ws["A3"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[3].height = 28

    ws.append(["", ""])

    # ── Overall totals
    _section("OVERALL", navy_fill)
    _data("Total Credits (₹)",          credit_total,                  bold=True)
    _data("Total Debits  (₹)",          debit_total,                   bold=True)
    _data("Net Balance   (₹)",          credit_total - debit_total,    bold=True)
    _data("Total Credit Transactions",  len(credits),  fmt="0")
    _data("Total Debit Transactions",   len(debits),   fmt="0")
    ws.append(["", ""])

    # ── Category breakdowns
    for label, txns, fill in (
        ("CREDIT BREAKDOWN BY CATEGORY", credits, green_fill),
        ("DEBIT BREAKDOWN BY CATEGORY",  debits,  red_fill),
    ):
        _section(label, fill)
        by_cat: dict[str, float] = {}
        for t in txns:
            cat = t.get("category") or "Others"
            by_cat[cat] = by_cat.get(cat, 0.0) + t["amount"]
        for cat, amt in sorted(by_cat.items(), key=lambda x: -x[1]):
            _data(f"  {cat}", amt)
        ws.append(["", ""])


# ── Public API ────────────────────────────────────────────────────────────────

def generate_summary_excel(transactions: list[dict], output_path: str) -> tuple[float, float]:
    """Build and save the complete summary workbook. Returns (credit_total, debit_total)."""
    wb = Workbook()

    credits = sorted(
        [t for t in transactions if t["type"] == "credit"], key=lambda x: x["date"]
    )
    debits = sorted(
        [t for t in transactions if t["type"] == "debit"], key=lambda x: x["date"]
    )

    ws_summary = wb.active
    ws_summary.title = "Summary"
    ws_summary.sheet_view.showGridLines = False

    ws_credit = wb.create_sheet("Credit")
    credit_total = write_transaction_sheet(ws_credit, credits, "credit")

    ws_debit = wb.create_sheet("Debit")
    debit_total = write_transaction_sheet(ws_debit, debits, "debit")

    write_summary_sheet(ws_summary, credits, debits, credit_total, debit_total)

    wb.save(output_path)
    return credit_total, debit_total
