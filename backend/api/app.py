from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from backend.api.models import ChatRequest, ChatResponse, FundsResponse, HealthResponse
from backend.config import load_settings
from backend.rag.chat import handle_chat
from backend.storage.metadata_store import MetadataStore

FRONTEND_STATIC_PATH = Path(__file__).resolve().parents[2] / "frontend" / "static"
UI_HTML_PATH = FRONTEND_STATIC_PATH / "index.html"


def create_app(
    metadata_path: Optional[str] = None,
    *,
    chat_retriever: Optional[object] = None,
    answer_generator: Optional[object] = None,
) -> FastAPI:
    settings = load_settings()
    app = FastAPI(
        title="Mutual Funds RAG API",
        version="0.2.0",
        description="API-first Python backend for source-grounded mutual fund facts.",
    )
    active_metadata_path = metadata_path or settings.sqlite_metadata_path
    app.mount(
        "/assets",
        StaticFiles(directory=FRONTEND_STATIC_PATH),
        name="frontend-assets",
    )

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def ui() -> HTMLResponse:
        try:
            return HTMLResponse(UI_HTML_PATH.read_text(encoding="utf-8"))
        except Exception as error:
            raise HTTPException(
                status_code=500, detail="Unable to load FundChat UI"
            ) from error

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return {"status": "ok"}

    @app.get("/funds", response_model=FundsResponse)
    def funds() -> dict:
        try:
            with MetadataStore(active_metadata_path) as store:
                return {
                    "funds": [
                        fund for fund in store.list_funds() if fund["status"] == "active"
                    ]
                }
        except Exception as error:
            raise HTTPException(
                status_code=500, detail="Unable to read fund metadata"
            ) from error

    @app.post(
        "/chat",
        response_model=ChatResponse,
        response_model_exclude_none=True,
    )
    def chat(request: ChatRequest) -> dict:
        try:
            return handle_chat(
                request.message,
                selected_fund_id=request.selectedFundId,
                metadata_path=active_metadata_path,
                retriever=chat_retriever,
                answer_generator=answer_generator,
            )
        except Exception as error:
            raise HTTPException(
                status_code=500, detail="Unable to process chat request"
            ) from error

    return app


app = create_app()
