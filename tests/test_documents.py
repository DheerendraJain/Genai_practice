from pathlib import Path

from app.documents import REPORTS, chunk_pages, validate_corpus


def test_corpus_manifest_has_fifteen_documents() -> None:
    assert len(REPORTS) == 15
    assert sum(item.bank == "State Bank of India" for item in REPORTS.values()) == 5
    assert sum(item.bank == "ICICI Bank" for item in REPORTS.values()) == 5
    assert sum(item.bank == "HDFC Bank" for item in REPORTS.values()) == 5


def test_hdfc_annual_return_is_not_mislabeled() -> None:
    identity = REPORTS["Annual-Return-FY-2025-26-combined-HDFC.pdf"]
    assert identity.document_type == "annual_return"


def test_chunking_keeps_page_boundary_and_overlap() -> None:
    chunks = list(chunk_pages([(7, "word " * 1000)], max_chars=1000, overlap=100))
    assert len(chunks) > 1
    assert all(page == 7 for page, _, _ in chunks)
    assert all(len(text) <= 1000 for _, _, text in chunks)


def test_validate_corpus_reports_missing() -> None:
    _, errors = validate_corpus(Path("tests/nonexistent-corpus"))
    assert len(errors) == 15
