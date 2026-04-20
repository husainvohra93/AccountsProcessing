"""
FastAPI application — F VOHRA & CO. Bank Statement Processor
Endpoints:
  GET  /                          → upload UI
  POST /process                   → upload file + client_slug, run pipeline, return stats
  GET  /download/{filename}       → stream the generated Excel
  GET  /clients                   → list all clients
  POST /clients                   → create a new client
  GET  /clients/{slug}/rules      → get client-specific rules
  POST /clients/{slug}/rules      → add a rule
  PUT  /clients/{slug}/rules/{id} → update a rule
  DELETE /clients/{slug}/rules/{id} → delete a rule
"""

import logging
import os
import shutil
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app.agent import BankStatementAgent
from app.rule_engine import (
    list_clients, create_client,
    get_client_rules, add_client_rule, update_client_rule, delete_client_rule,
    get_client_comments, add_client_comment, update_client_comment, delete_client_comment,
)

load_dotenv()

logging.basicConfig(level=logging.INFO)
logging.getLogger("app").setLevel(logging.DEBUG)
logger = logging.getLogger(__name__)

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


# ── Upload UI ─────────────────────────────────────────────────────────────────

@app.get("/")
async def index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


# ── Process statement ─────────────────────────────────────────────────────────

@app.post("/process")
async def process_statement(
    file:        UploadFile = File(...),
    client_slug: str        = Form(""),
):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Please upload a PDF or Excel file.",
        )

    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name

    try:
        file_type = "pdf" if ext == ".pdf" else "excel"
        agent     = BankStatementAgent(
            output_dir=OUTPUT_DIR,
            client_slug=client_slug.strip() or None,
        )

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


# ── Download ──────────────────────────────────────────────────────────────────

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


# ── Client management ─────────────────────────────────────────────────────────

@app.get("/clients")
async def api_list_clients():
    return JSONResponse(list_clients())


class ClientCreate(BaseModel):
    client_name: str


@app.post("/clients", status_code=201)
async def api_create_client(body: ClientCreate):
    try:
        return JSONResponse(create_client(body.client_name.strip()), status_code=201)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@app.get("/clients/{slug}/rules")
async def api_get_rules(slug: str):
    try:
        return JSONResponse(get_client_rules(slug))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


class RuleBody(BaseModel):
    keyword:  str
    category: str
    type:     str   # "credit" | "debit" | "both"


@app.post("/clients/{slug}/rules", status_code=201)
async def api_add_rule(slug: str, body: RuleBody):
    if body.type not in ("credit", "debit", "both"):
        raise HTTPException(status_code=400, detail="type must be 'credit', 'debit', or 'both'.")
    try:
        mapping = add_client_rule(slug, body.keyword, body.category, body.type)
        return JSONResponse(mapping, status_code=201)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.put("/clients/{slug}/rules/{rule_id}")
async def api_update_rule(slug: str, rule_id: str, body: RuleBody):
    if body.type not in ("credit", "debit", "both"):
        raise HTTPException(status_code=400, detail="type must be 'credit', 'debit', or 'both'.")
    try:
        mapping = update_client_rule(slug, rule_id, body.keyword, body.category, body.type)
        return JSONResponse(mapping)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.delete("/clients/{slug}/rules/{rule_id}", status_code=204)
async def api_delete_rule(slug: str, rule_id: str):
    try:
        delete_client_rule(slug, rule_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ── Keyword comment management ─────────────────────────────────────────────────

class CommentBody(BaseModel):
    keyword: str
    comment: str
    type:    str   # "credit" | "debit" | "both"


@app.get("/clients/{slug}/comments")
async def api_get_comments(slug: str):
    try:
        return JSONResponse(get_client_comments(slug))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/clients/{slug}/comments", status_code=201)
async def api_add_comment(slug: str, body: CommentBody):
    if body.type not in ("credit", "debit", "both"):
        raise HTTPException(status_code=400, detail="type must be 'credit', 'debit', or 'both'.")
    try:
        mapping = add_client_comment(slug, body.keyword, body.comment, body.type)
        return JSONResponse(mapping, status_code=201)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.put("/clients/{slug}/comments/{comment_id}")
async def api_update_comment(slug: str, comment_id: str, body: CommentBody):
    if body.type not in ("credit", "debit", "both"):
        raise HTTPException(status_code=400, detail="type must be 'credit', 'debit', or 'both'.")
    try:
        mapping = update_client_comment(slug, comment_id, body.keyword, body.comment, body.type)
        return JSONResponse(mapping)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.delete("/clients/{slug}/comments/{comment_id}", status_code=204)
async def api_delete_comment(slug: str, comment_id: str):
    try:
        delete_client_comment(slug, comment_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
