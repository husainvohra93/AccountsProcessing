"""
FastAPI application — F VOHRA & CO. Bank Statement Processor
Endpoints:
  GET  /            → upload UI
  POST /process     → upload file, run pipeline, return {filename, stats}
  GET  /download/{filename} → stream the generated Excel
"""

import os
import uuid
import shutil
import tempfile
from pathlib import Path

import logging
import anthropic
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()
from fastapi import FastAPI, File, UploadFile, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.parser import parse_pdf, parse_excel
from app.normalizer import normalize_transactions
from app.categorizer import categorize_transactions
from app.output import generate_summary_excel


# ── App setup ─────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "temp_outputs"
OUTPUT_DIR.mkdir(exist_ok=True)

app = FastAPI(
    title="F VOHRA & CO. — Bank Statement Processor",
    docs_url=None,
    redoc_url=None,
)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

ALLOWED_EXTENSIONS = {".pdf", ".xlsx", ".xls", ".xlsm"}
MAX_FILE_MB = int(os.getenv("MAX_FILE_MB", "20"))


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/")
async def index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.post("/process")
async def process_statement(file: UploadFile = File(...)):
    # Validate extension
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Please upload a PDF or Excel file.",
        )

    # Validate API key
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="Server configuration error: ANTHROPIC_API_KEY is not set.",
        )

    # Save upload to a temp file
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name

    try:
        # ── Parse ──────────────────────────────────────────────────────────
        if ext == ".pdf":
            df = parse_pdf(tmp_path)
        else:
            df = parse_excel(tmp_path)

        # ── Normalize ──────────────────────────────────────────────────────
        transactions = normalize_transactions(df)
        if not transactions:
            raise ValueError("No transactions found. Check that the file contains a valid statement table.")

        # ── Categorize ─────────────────────────────────────────────────────
        client = anthropic.Anthropic(api_key=api_key)
        transactions = categorize_transactions(transactions, client)

        # ── Generate output ────────────────────────────────────────────────
        output_name = f"{uuid.uuid4().hex}_summary.xlsx"
        output_path = str(OUTPUT_DIR / output_name)
        credit_total, debit_total = generate_summary_excel(transactions, output_path)

        n_credits = sum(1 for t in transactions if t["type"] == "credit")
        n_debits  = sum(1 for t in transactions if t["type"] == "debit")

        return JSONResponse({
            "status": "ok",
            "filename": output_name,
            "stats": {
                "total_transactions": len(transactions),
                "credit_count":   n_credits,
                "debit_count":    n_debits,
                "credit_total":   round(credit_total, 2),
                "debit_total":    round(debit_total, 2),
                "net_balance":    round(credit_total - debit_total, 2),
            },
        })

    except Exception as exc:
        logger.exception("Processing failed: %s", exc)
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    finally:
        os.unlink(tmp_path)


@app.get("/download/{filename}")
async def download_summary(filename: str):
    # Prevent path traversal
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    file_path = OUTPUT_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found or has expired.")

    return FileResponse(
        path=str(file_path),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="Bank_Summary_FVohraAndCo.xlsx",
    )
