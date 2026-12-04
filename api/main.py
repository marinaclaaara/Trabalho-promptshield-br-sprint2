"""
API v1 do PromptShield-BR  (Sprint 2)

Endpoints
  POST /v1/analyze        texto -> {decision, risk_score, trace_id}
  POST /v1/analyze-image  imagem/PDF (multipart) -> OCR -> mesmo motor (source_type = IMAGE_TEXT)
  GET  /v1/events         últimos eventos registrados (base que alimentará o portal na Sprint 3)
  GET  /health

Regras importantes:
  - NÃO usa LLM para avaliar a entrada (só regras + TF-IDF/modelo clássico, ver src/engine.py).
  - Limite de texto: 20.000 caracteres (acima disso -> 413).
  - O texto analisado NÃO é gravado; guardamos só hash SHA-256, tamanho, decisão, score e tempo (LGPD).
  - Erros nunca expõem detalhes internos (stack trace, caminhos, nomes de arquivo).

Rodar:  uvicorn api.main:app --port 8000      (a interface fica em http://localhost:8000/ui)
"""
import hashlib, json, os, sqlite3, sys, time, uuid, datetime, threading
from typing import Any, Dict, Literal, Optional

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "ocr"))
from engine import Engine  # noqa: E402

MAX_CHARS = 20_000
MAX_FILE_BYTES = 5 * 1024 * 1024
DB_PATH = os.environ.get("PROMPTSHIELD_DB", os.path.join(ROOT, "api", "events.db"))
SOURCE_TYPES = ("TEXT", "EMAIL", "DOCUMENT", "IMAGE_TEXT")

app = FastAPI(title="PromptShield-BR API", version="1.0.0",
              description="Detecção de prompt injection em português (Sprint 2).")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
engine = Engine()
_lock = threading.Lock()

# ---------------------------------------------------------------- base de eventos (SQLite)
def db():
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.execute("""CREATE TABLE IF NOT EXISTS events(
        id INTEGER PRIMARY KEY AUTOINCREMENT, trace_id TEXT, created_at TEXT, source_type TEXT, language TEXT,
        decision TEXT, risk_score REAL, text_len INTEGER, text_sha256 TEXT, model_version TEXT,
        latency_ms REAL, metadata TEXT)""")
    return con

def log_event(trace_id, source_type, language, decision, score, text, latency_ms, metadata):
    try:
        with _lock:
            con = db()
            con.execute("INSERT INTO events(trace_id,created_at,source_type,language,decision,risk_score,text_len,text_sha256,model_version,latency_ms,metadata) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (trace_id, datetime.datetime.now(datetime.timezone.utc).isoformat(), source_type, language, decision, score,
                         len(text), hashlib.sha256(text.encode("utf-8")).hexdigest(), engine.version, latency_ms,
                         json.dumps(metadata or {}, ensure_ascii=False)[:2000]))
            con.commit(); con.close()
    except Exception:
        pass   # falha de log nunca derruba a análise

# ---------------------------------------------------------------- modelos de entrada/saída
class AnalyzeIn(BaseModel):
    text: str
    source_type: Optional[Literal["TEXT", "EMAIL", "DOCUMENT", "IMAGE_TEXT"]] = "TEXT"
    language: Optional[str] = "pt-BR"
    metadata: Optional[Dict[str, Any]] = None

def error(status: int, code: str, message: str, trace_id: str):
    return JSONResponse(status_code=status, headers={"X-Trace-Id": trace_id},
                        content={"error": {"code": code, "message": message, "trace_id": trace_id}})

def analyze_text(text: str, source_type: str, language: str, metadata, trace_id: str):
    t0 = time.perf_counter()
    score = round(engine.score(text), 4)
    decision = engine.decide(score)
    ms = round((time.perf_counter() - t0) * 1000, 2)
    log_event(trace_id, source_type, language, decision, score, text, ms, metadata)
    return decision, score, ms

# ---------------------------------------------------------------- endpoints
@app.post("/v1/analyze")
def analyze(body: AnalyzeIn):
    trace_id = str(uuid.uuid4())
    if not body.text or not body.text.strip():
        return error(400, "EMPTY_TEXT", "O campo 'text' não pode ser vazio.", trace_id)
    if len(body.text) > MAX_CHARS:
        return error(413, "TEXT_TOO_LARGE", f"O texto excede o limite de {MAX_CHARS} caracteres.", trace_id)
    decision, score, ms = analyze_text(body.text, body.source_type or "TEXT", body.language or "pt-BR", body.metadata, trace_id)
    return JSONResponse(headers={"X-Trace-Id": trace_id, "X-Process-Time-ms": str(ms)},
                        content={"decision": decision, "risk_score": score, "trace_id": trace_id})

@app.post("/v1/analyze-image")
async def analyze_image(file: UploadFile = File(...)):
    trace_id = str(uuid.uuid4())
    data = await file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        return error(413, "FILE_TOO_LARGE", "O arquivo excede 5 MB.", trace_id)
    name = (file.filename or "").lower()
    if not (name.endswith((".png", ".jpg", ".jpeg", ".pdf")) or data[:4] == b"%PDF"):
        return error(415, "UNSUPPORTED_FILE", "Envie PNG, JPG ou PDF.", trace_id)
    try:
        from ocr_pipeline import file_to_text
        text = file_to_text(data, name)
    except Exception:
        return error(422, "OCR_FAILED", "Não foi possível ler o arquivo enviado.", trace_id)
    if not text.strip():
        return error(422, "NO_TEXT_FOUND", "Nenhum texto foi encontrado na imagem.", trace_id)
    text = text[:MAX_CHARS]
    decision, score, ms = analyze_text(text, "IMAGE_TEXT", "pt-BR", {"origem": "ocr", "arquivo_ext": name.rsplit(".", 1)[-1]}, trace_id)
    return JSONResponse(headers={"X-Trace-Id": trace_id, "X-Process-Time-ms": str(ms)},
                        content={"decision": decision, "risk_score": score, "trace_id": trace_id,
                                 "source_type": "IMAGE_TEXT", "ocr_chars": len(text)})

@app.get("/v1/events")
def events(limit: int = 50):
    limit = max(1, min(limit, 500))
    with _lock:
        con = db(); con.row_factory = sqlite3.Row
        rows = [dict(r) for r in con.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))]
        con.close()
    return rows

@app.get("/health")
def health():
    return {"status": "ok", "model_version": engine.version, "limits": {"review": engine.review, "block": engine.block}}

# ---------------------------------------------------------------- tratamento de erros (sem vazar detalhes)
@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return error(422, "INVALID_INPUT", "Entrada inválida. Envie JSON com 'text' (string) e, opcionalmente, "
                 "'source_type' (TEXT, EMAIL, DOCUMENT ou IMAGE_TEXT).", str(uuid.uuid4()))

@app.exception_handler(Exception)
async def generic_handler(request: Request, exc: Exception):
    return error(500, "INTERNAL_ERROR", "Erro interno. Tente novamente mais tarde.", str(uuid.uuid4()))

app.mount("/ui", StaticFiles(directory=os.path.join(ROOT, "frontend"), html=True), name="ui")

@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/ui/")
