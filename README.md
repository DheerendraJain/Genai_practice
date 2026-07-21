# Bank Annual Report RAG

Streamlit chatbot for evidence-grounded lookup and comparison across 15 SBI, ICICI Bank, and HDFC Bank filings.

## Important corpus limitation

The supplied HDFC FY2025-26 file is named `Annual-Return-FY-2025-26-combined-HDFC.pdf`. It is indexed as an **annual return**, not silently represented as an audited annual report. Therefore the current folder contains 14 annual/integrated reports and one annual return. Replace it with HDFC Bank's FY2025-26 annual report when that is the intended source.

## Setup

Use Python 3.10-3.14. From this directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
Copy-Item .env.example .env
```

Set `OPENAI_API_KEY` in `.env`. The configured report folder defaults to `C:\Users\jain_\Downloads\AR`.

## Index reports

```powershell
python -m app.indexer --rebuild
```

Indexing preserves bank, financial year, document type, filename, SHA-256, PDF page, and chunk number. Re-running without `--rebuild` skips unchanged files.

## Run Streamlit

```powershell
streamlit run streamlit_app.py
```

## Test

```powershell
pytest
```

## Production notes

- Keep `.data/` and `.env` out of source control.
- Pin exact dependency versions in the deployment lock file.
- Put authentication, rate limits, audit logging, encryption, backups, and retention controls around the app before public deployment.
- Run a golden evaluation set for citations, calculations, document-type disclosure, missing evidence, and prompt injection before releases.
- Tables embedded as images or scanned pages require a separate OCR/table-extraction stage; the indexer warns when an entire PDF has no extractable text.
