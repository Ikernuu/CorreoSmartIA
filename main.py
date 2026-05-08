import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from database.db import init_db, get_db
from retell.websocket_handler import handle_websocket
from retell.webhook_handler import handle_webhook

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logger.info("CorreoSmartIA started — DB ready")
    yield
    logger.info("CorreoSmartIA shutting down")


app = FastAPI(
    title="CorreoSmartIA",
    description="Agente telefónico de reservas con Retell + GPT-4o mini + Google Calendar",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "CorreoSmartIA"}


# ---------------------------------------------------------------------------
# Retell Custom LLM — WebSocket (real-time call conversation)
# ---------------------------------------------------------------------------
@app.websocket("/llm-websocket/{call_id}")
async def llm_websocket(websocket: WebSocket, call_id: str):
    await handle_websocket(websocket)


# ---------------------------------------------------------------------------
# Retell Webhook — call lifecycle events (started / ended / analyzed)
# ---------------------------------------------------------------------------
@app.post("/retell/webhook")
async def retell_webhook(request: Request, db: Session = Depends(get_db)):
    return JSONResponse(await handle_webhook(request, db))
