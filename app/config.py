from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    reports_dir: Path = Path(os.getenv("REPORTS_DIR", r"C:\Users\jain_\Downloads\AR"))
    chroma_dir: Path = Path(os.getenv("CHROMA_DIR", ".data/chroma"))
    collection_name: str = "bank_annual_reports_v1"
    chat_model: str = os.getenv("OPENAI_CHAT_MODEL", "gpt-4.1-mini")
    embedding_model: str = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
    top_k: int = int(os.getenv("RAG_TOP_K", "16"))
    max_context_chars: int = int(os.getenv("RAG_MAX_CONTEXT_CHARS", "60000"))


settings = Settings()

