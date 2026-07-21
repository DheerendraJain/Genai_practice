from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class ReportIdentity:
    bank: str
    financial_year: str
    document_type: str = "annual_report"


REPORTS: dict[str, ReportIdentity] = {
    "Annual-Return-FY-2025-26-combined-HDFC.pdf": ReportIdentity("HDFC Bank", "FY2025-26", "annual_return"),
    "HDFC_Bank_Annual_Report_2024_25-310202.pdf": ReportIdentity("HDFC Bank", "FY2024-25"),
    "integrated-annual-report-2021-22-HDFC.pdf": ReportIdentity("HDFC Bank", "FY2021-22"),
    "integrated-annual-report-2022-23-HDFC.pdf": ReportIdentity("HDFC Bank", "FY2022-23"),
    "integrated-annual-report-2023-24_HDFC.pdf": ReportIdentity("HDFC Bank", "FY2023-24"),
    "ICICI Bank AR 2025_050825_C2C.pdf": ReportIdentity("ICICI Bank", "FY2024-25"),
    "ICICI Bank REPORT 2023.pdf": ReportIdentity("ICICI Bank", "FY2022-23"),
    "ICICI Bank Report_2024.pdf": ReportIdentity("ICICI Bank", "FY2023-24"),
    "icici-bank-annual-report-fy21.pdf": ReportIdentity("ICICI Bank", "FY2020-21"),
    "icici-bank-ir-2022.pdf": ReportIdentity("ICICI Bank", "FY2021-22"),
    "SBI_Annual Report FY2025.pdf": ReportIdentity("State Bank of India", "FY2024-25"),
    "SBI_Annual Report FY2026.pdf": ReportIdentity("State Bank of India", "FY2025-26"),
    "SBI_Annual_Report_2022.pdf": ReportIdentity("State Bank of India", "FY2021-22"),
    "sbi_Annual_Report_2023.pdf": ReportIdentity("State Bank of India", "FY2022-23"),
    "SBI_Annual_Report_2024.pdf": ReportIdentity("State Bank of India", "FY2023-24"),
}


def validate_corpus(directory: Path) -> tuple[list[Path], list[str]]:
    found = {p.name: p for p in directory.glob("*.pdf")}
    errors = [f"Missing expected report: {name}" for name in REPORTS if name not in found]
    errors += [f"Unrecognized PDF (add metadata mapping): {name}" for name in found if name not in REPORTS]
    return [found[name] for name in REPORTS if name in found], errors


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ").replace("\u00ad", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_pages(pages: Iterable[tuple[int, str]], max_chars: int = 4200, overlap: int = 450):
    """Yield page-bounded chunks so citations always retain a real PDF page."""
    for page_number, raw_text in pages:
        text = clean_text(raw_text)
        if not text:
            continue
        start = 0
        chunk_number = 0
        while start < len(text):
            end = min(start + max_chars, len(text))
            if end < len(text):
                boundary = max(text.rfind("\n", start, end), text.rfind(". ", start, end))
                if boundary > start + max_chars // 2:
                    end = boundary + 1
            value = text[start:end].strip()
            if value:
                yield page_number, chunk_number, value
                chunk_number += 1
            if end >= len(text):
                break
            start = max(start + 1, end - overlap)

