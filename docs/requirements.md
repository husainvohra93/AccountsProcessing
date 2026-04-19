# Requirements — Bank Statement Processor
**F VOHRA & CO. · Chartered Accountants**

---

## 1. Purpose

Automate the conversion of raw Indian bank statements into a professionally formatted, AI-categorised Excel summary. Eliminates manual classification of transactions and reduces preparation time for client accounts.

---

## 2. Functional Requirements

### 2.1 Input
| # | Requirement |
|---|-------------|
| FR-01 | Accept bank statements in **PDF** (digital, non-scanned) format |
| FR-02 | Accept bank statements in **Excel** format (.xlsx, .xls, .xlsm) |
| FR-03 | Support statements from all major Indian banks: SBI, HDFC, ICICI, Axis, Kotak, PNB, BOB, and others |
| FR-04 | Handle varying column layouts automatically (no manual column mapping required) |
| FR-05 | Detect and skip non-data rows (bank address, account info headers, opening/closing balance rows) |

### 2.2 Processing
| # | Requirement |
|---|-------------|
| FR-06 | Parse transaction date in all common Indian formats (dd/mm/yyyy, dd-Mon-yy, etc.) |
| FR-07 | Extract: Date, Transaction Description, Debit Amount, Credit Amount, Cheque/Reference Number |
| FR-08 | Separate transactions into **Credit** and **Debit** buckets |
| FR-09 | Use Claude AI (Anthropic) to assign a **category/nature** comment to every transaction |
| FR-10 | Extract cheque/reference numbers from either a dedicated column or embedded in the description |

### 2.3 Output
| # | Requirement |
|---|-------------|
| FR-11 | Generate a single Excel workbook with **3 sheets**: Summary, Credit, Debit |
| FR-12 | **Credit sheet** columns: Sr No. · Date · Transaction Remarks · Cheque/Ref No. · Amount (₹) · Comments |
| FR-13 | **Debit sheet** columns: same as Credit |
| FR-14 | **Summary sheet**: overall totals, transaction counts, and category-wise breakdown for both credits and debits |
| FR-15 | Rows sorted chronologically within each sheet |
| FR-16 | Grand total row at the bottom of each transaction sheet |
| FR-17 | Auto-filter enabled on all columns |
| FR-18 | Freeze top header row |

### 2.4 Web UI
| # | Requirement |
|---|-------------|
| FR-19 | Browser-based upload interface (drag-and-drop or click-to-browse) |
| FR-20 | Real-time processing status with step indicators |
| FR-21 | Display summary statistics (credit total, debit total, net balance) before download |
| FR-22 | One-click download of the generated Excel |
| FR-23 | Graceful error display with actionable messages |

---

## 3. Credit Categories
| Category | Typical Triggers |
|----------|-----------------|
| Salary | SALARY, SAL, monthly fixed credits from employer |
| Business Income | Client payments, invoices |
| Bank Interest | INT, INTEREST on savings/current account |
| FD Interest | Fixed deposit interest credits |
| Mutual Fund Redemption | MF redemption, FOLIO payouts |
| LIC Maturity/Claim | LIC, insurance policy maturity |
| Pension/Superannuation | PENSION, SUPERANNUATION, GRATUITY |
| Dividend | DIV, DIVIDEND from stocks/MFs |
| Rental Income | RENT received, HRA |
| Refund/Reversal | REFUND, REVERSAL, credit notes |
| Tax Refund | ITREFUND, income tax refund from NSDL |
| Gift/Transfer Received | Family transfers, personal receipts |
| Loan Disbursed | Loan amount credited by bank |
| Others | Unclassifiable credits |

## 4. Debit Categories
| Category | Typical Triggers |
|----------|-----------------|
| Rent | RENT paid, lease payments |
| Mutual Fund SIP | NACH/ECS for SIP, recurring MF debits |
| Mutual Fund Investment | Lump sum MF purchase |
| LIC/Insurance Premium | LIC, HDFC Life, SBI Life premiums |
| Income Tax Payment | CHALLAN, ITNS, advance tax |
| GST/TDS Payment | GST, TDS remittance |
| Food & Dining | Zomato, Swiggy, restaurants |
| Utilities | Electricity, water, gas, BESCOM, MSEB |
| Mobile/Internet/DTH | Airtel, Jio, BSNL, Tata Sky |
| Medical | Hospitals, pharmacies, diagnostics |
| Shopping | Amazon, Flipkart, retail stores |
| Travel & Transport | IRCTC, airlines, Uber, Ola, petrol |
| EMI/Loan Repayment | Home/car/personal loan EMIs |
| Credit Card Payment | HDFC CC, ICICI CC bill payments |
| ATM Withdrawal | ATM, CDM cash transactions |
| Transfer to Family/Friends | NEFT/UPI to family members |
| Education | School/college fees, coaching |
| Entertainment | OTT, movies, events |
| Charity/Donation | NGO, temple, PMCARES |
| Bank Charges | Service charges, GST on charges |
| Investment | Stock purchases, bonds |
| Others | Unclassifiable debits |

---

## 5. Non-Functional Requirements

| # | Requirement |
|---|-------------|
| NFR-01 | Max file size: **20 MB** |
| NFR-02 | Supported file types: `.pdf`, `.xlsx`, `.xls`, `.xlsm` |
| NFR-03 | Processing time target: under 90 seconds for up to 500 transactions |
| NFR-04 | No data stored permanently — temp files cleaned after download |
| NFR-05 | API key stored as environment variable, never hard-coded |
| NFR-06 | Works on Windows and Linux/Mac |

---

## 6. Constraints & Limitations

- **Scanned PDFs**: Not supported. The PDF must be a digital (text-selectable) export from the bank.
- **Password-protected files**: Must be unlocked before uploading.
- **Image-only Excel sheets**: Not supported.
- **Internet connection**: Required for Claude AI categorisation.
