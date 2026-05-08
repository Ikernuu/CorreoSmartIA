import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from database.db import init_db
from retell.websocket_handler import handle_retell_websocket
from retell.webhook_handler import router as webhook_router
from analysis.analyzer import get_weekly_report

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Iniciando servidor y creando tablas de base de datos...")
    await init_db()
    logger.info("Servidor listo.")
    yield
    logger.info("Servidor detenido.")


app = FastAPI(
    title="Agente de Voz IA - Reformas",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Webhook HTTP de Retell (eventos de llamada)
app.include_router(webhook_router)


@app.websocket("/llm-websocket/{call_id}")
async def retell_llm_websocket(websocket: WebSocket, call_id: str):
    """Endpoint WebSocket para Retell Custom LLM."""
    await handle_retell_websocket(websocket)


@app.get("/health")
async def health_check():
    return {"status": "ok"}


@app.get("/report")
async def weekly_report():
    """Reporte semanal de rendimiento del agente."""
    return await get_weekly_report()
