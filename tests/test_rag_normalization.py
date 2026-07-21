from app.rag import BankRAG


def test_bank_alias_normalization() -> None:
    assert BankRAG.normalize_bank("SBI") == "State Bank of India"
    assert BankRAG.normalize_bank("ICICI Bank Limited") == "ICICI Bank"
    assert BankRAG.normalize_bank("HDFC") == "HDFC Bank"


def test_financial_year_normalization() -> None:
    assert BankRAG.normalize_year("2024-2025") == "FY2024-25"
    assert BankRAG.normalize_year("FY2024-25") == "FY2024-25"
    assert BankRAG.normalize_year("2024") == "FY2024-25"
