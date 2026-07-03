from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional


DEFAULT_METADATA_PATH = "./data/metadata.sqlite"
DEFAULT_GROQ_CHAT_MODEL = "llama-3.1-8b-instant"
DEFAULT_GROQ_MAX_TOKENS = 180
DEFAULT_GROQ_CONTEXT_MAX_ITEMS = 3
DEFAULT_GROQ_EVIDENCE_CHAR_LIMIT = 700
DEFAULT_CHROMA_COLLECTION = "mutual_fund_chunks"
DEFAULT_CHROMA_TENANT = "default_tenant"
DEFAULT_CHROMA_DATABASE = "default_database"
DEFAULT_BGE_MODEL = "BAAI/bge-base-en-v1.5"
DEFAULT_BGE_DIMENSIONS = 768
DEFAULT_BGE_NORMALIZE = True
DEFAULT_BGE_QUERY_INSTRUCTION = (
    "Represent this sentence for searching relevant passages:"
)
PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    groq_api_key: str = ""
    groq_chat_model: str = DEFAULT_GROQ_CHAT_MODEL
    groq_max_tokens: int = DEFAULT_GROQ_MAX_TOKENS
    groq_context_max_items: int = DEFAULT_GROQ_CONTEXT_MAX_ITEMS
    groq_evidence_char_limit: int = DEFAULT_GROQ_EVIDENCE_CHAR_LIMIT
    bge_embedding_model: str = DEFAULT_BGE_MODEL
    bge_embedding_dimensions: int = DEFAULT_BGE_DIMENSIONS
    bge_normalize_embeddings: bool = DEFAULT_BGE_NORMALIZE
    bge_query_instruction: str = DEFAULT_BGE_QUERY_INSTRUCTION
    bge_embedding_endpoint: str = ""
    bge_embedding_api_key: str = ""
    chroma_url: str = ""
    chroma_collection_name: str = DEFAULT_CHROMA_COLLECTION
    chroma_tenant: str = DEFAULT_CHROMA_TENANT
    chroma_database: str = DEFAULT_CHROMA_DATABASE
    chroma_persist_path: str = "./data/chroma"
    sqlite_metadata_path: str = DEFAULT_METADATA_PATH
    ingestion_schedule: str = ""


def load_settings(env: Optional[Mapping[str, str]] = None) -> Settings:
    source = env if env is not None else load_env_sources()
    return Settings(
        groq_api_key=source.get("GROQ_API_KEY", ""),
        groq_chat_model=source.get("GROQ_CHAT_MODEL", DEFAULT_GROQ_CHAT_MODEL),
        groq_max_tokens=parse_int(
            source.get("GROQ_MAX_TOKENS"), DEFAULT_GROQ_MAX_TOKENS
        ),
        groq_context_max_items=parse_int(
            source.get("GROQ_CONTEXT_MAX_ITEMS"), DEFAULT_GROQ_CONTEXT_MAX_ITEMS
        ),
        groq_evidence_char_limit=parse_int(
            source.get("GROQ_EVIDENCE_CHAR_LIMIT"), DEFAULT_GROQ_EVIDENCE_CHAR_LIMIT
        ),
        bge_embedding_model=source.get("BGE_EMBEDDING_MODEL", DEFAULT_BGE_MODEL),
        bge_embedding_dimensions=parse_int(
            source.get("BGE_EMBEDDING_DIMENSIONS"), DEFAULT_BGE_DIMENSIONS
        ),
        bge_normalize_embeddings=parse_bool(
            source.get("BGE_NORMALIZE_EMBEDDINGS"), DEFAULT_BGE_NORMALIZE
        ),
        bge_query_instruction=source.get(
            "BGE_QUERY_INSTRUCTION", DEFAULT_BGE_QUERY_INSTRUCTION
        ),
        bge_embedding_endpoint=source.get("BGE_EMBEDDING_ENDPOINT", ""),
        bge_embedding_api_key=source.get("BGE_EMBEDDING_API_KEY", ""),
        chroma_url=source.get("CHROMA_URL", ""),
        chroma_collection_name=source.get(
            "CHROMA_COLLECTION_NAME", DEFAULT_CHROMA_COLLECTION
        ),
        chroma_tenant=source.get("CHROMA_TENANT", DEFAULT_CHROMA_TENANT),
        chroma_database=source.get("CHROMA_DATABASE", DEFAULT_CHROMA_DATABASE),
        chroma_persist_path=source.get("CHROMA_PERSIST_PATH", "./data/chroma"),
        sqlite_metadata_path=source.get("SQLITE_METADATA_PATH", DEFAULT_METADATA_PATH),
        ingestion_schedule=source.get("INGESTION_SCHEDULE", ""),
    )


def load_env_sources() -> Mapping[str, str]:
    merged = dict(parse_dotenv_file(PROJECT_ROOT / ".env"))
    merged.update(os.environ)
    return merged


def parse_dotenv_file(path: Path) -> Mapping[str, str]:
    if not path.exists():
        return {}

    values = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            values[key] = value
    return values


def parse_bool(value: Optional[str], default: bool) -> bool:
    if value is None or str(value).strip() == "":
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def parse_int(value: Optional[str], default: int) -> int:
    if value is None or str(value).strip() == "":
        return default
    try:
        return int(value)
    except ValueError:
        return default
