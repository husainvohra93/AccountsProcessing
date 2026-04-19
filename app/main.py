"""
FastAPI application — F VOHRA & CO. Bank Statement Processor
Endpoints:
  GET  /            → upload UI
  POST /process     → upload file, run agent pipeline, return {filename, stats, summary}
  GET  /download/{filename} → stream the generated Excel
"""

import logging
import os
import shutil
import tempfile
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.agent import BankStatementAgent

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── App setup ─────────────────────────────────────────────────────────────────

BASE_DIR   = Path(__file__).resolve().parent.parent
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
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Please upload a PDF or Excel file.",
        )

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
        file_type = "pdf" if ext == ".pdf" else "excel"
        client    = anthropic.Anthropic(api_key=api_key)
        agent     = BankStatementAgent(client=client, output_dir=OUTPUT_DIR)

        result = agent.process(file_path=tmp_path, file_type=file_type)

        if result.get("status") != "ok":
            raise HTTPException(status_code=422, detail=result.get("detail", "Processing failed."))

        return JSONResponse({
            "status":   "ok",
            "filename": result["filename"],
            "summary":  result.get("summary", ""),
            "stats":    result["stats"],
        })

    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Agent processing failed: %s", exc)
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    finally:
        os.unlink(tmp_path)


@app.get("/download/{filename}")
async def download_summary(filename: str):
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
