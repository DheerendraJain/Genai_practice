from __future__ import annotations

import argparse
import sys
from pathlib import Path

import chromadb
from openai import OpenAI
from pypdf import PdfReader

from app.config import settings
from app.documents import REPORTS, chunk_pages, file_sha256, validate_corpus


def batched(values: list, size: int):
    for offset in range(0, len(values), size):
        yield values[offset : offset + size]


def index_reports(reports_dir: Path, rebuild: bool = False) -> tuple[int, list[str]]:
    paths, problems = validate_corpus(reports_dir)
    if not paths:
        raise RuntimeError(f"No recognized PDFs found in {reports_dir}")

    client = OpenAI()
    chroma = chromadb.PersistentClient(path=str(settings.chroma_dir))
    if rebuild:
        try:
            chroma.delete_collection(settings.collection_name)
        except Exception:
            pass
    collection = chroma.get_or_create_collection(settings.collection_name, metadata={"hnsw:space": "cosine"})
    indexed = 0

    for path in paths:
        identity = REPORTS[path.name]
        sha = file_sha256(path)
        existing = collection.get(where={"source_sha256": sha}, limit=1)
        if existing["ids"]:
            continue

        reader = PdfReader(str(path))
        pages = ((number, page.extract_text() or "") for number, page in enumerate(reader.pages, start=1))
        chunks = list(chunk_pages(pages))
        if not chunks:
            problems.append(f"No extractable text: {path.name}; OCR may be required")
            continue

        for group in batched(chunks, 64):
            texts = [item[2] for item in group]
            response = client.embeddings.create(model=settings.embedding_model, input=texts)
            ids = [f"{sha[:16]}-p{page}-c{chunk}" for page, chunk, _ in group]
            metadata = [
                {
                    "bank": identity.bank,
                    "financial_year": identity.financial_year,
                    "document_type": identity.document_type,
                    "source_file": path.name,
                    "source_path": str(path),
                    "source_sha256": sha,
                    "page": page,
                    "chunk": chunk,
                }
                for page, chunk, _ in group
            ]
            collection.add(
                ids=ids,
                documents=texts,
                metadatas=metadata,
                embeddings=[row.embedding for row in response.data],
            )
            indexed += len(group)
        print(f"Indexed {path.name}: {len(chunks)} chunks")
    return indexed, problems


def main() -> None:
    parser = argparse.ArgumentParser(description="Index bank annual reports")
    parser.add_argument("--reports-dir", type=Path, default=settings.reports_dir)
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    try:
        count, problems = index_reports(args.reports_dir, args.rebuild)
    except Exception as exc:
        print(f"Indexing failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    print(f"Added {count} chunks")
    for problem in problems:
        print(f"WARNING: {problem}")


if __name__ == "__main__":
    main()

