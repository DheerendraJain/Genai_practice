from __future__ import annotations

import os

import streamlit as st

from app.config import settings
from app.documents import REPORTS, validate_corpus

st.set_page_config(page_title="Bank Annual Report Analyst", page_icon="🏦", layout="wide")
st.title("Bank Annual Report Analyst")
st.caption("Evidence-grounded answers from SBI, ICICI Bank, and HDFC Bank company filings")

paths, corpus_problems = validate_corpus(settings.reports_dir)
with st.sidebar:
    st.header("Corpus status")
    st.metric("Recognized PDFs", len(paths), "/ 15")
    st.write(f"Reports folder: `{settings.reports_dir}`")
    if not os.getenv("OPENAI_API_KEY"):
        st.error("OPENAI_API_KEY is not configured.")
    if corpus_problems:
        for problem in corpus_problems:
            st.warning(problem)
    st.warning("HDFC FY2025-26 is an Annual Return, not an Annual Report; answers must disclose this distinction.")
    with st.expander("Indexed document map"):
        for filename, identity in REPORTS.items():
            st.write(f"**{identity.bank} · {identity.financial_year}** · {identity.document_type}\n\n`{filename}`")

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

question = st.chat_input("Ask or compare a metric across banks and financial years…")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        try:
            from app.rag import BankRAG

            with st.spinner("Retrieving evidence and checking the answer…"):
                result = BankRAG().answer(question, st.session_state.messages[:-1])
            st.markdown(result.text)
            with st.expander(f"Retrieved evidence ({len(result.sources)} chunks)"):
                unique = {(s["bank"], s["financial_year"], s["page"], s["source_file"], s["document_type"]) for s in result.sources}
                for bank, year, page, filename, doc_type in sorted(unique):
                    st.write(f"- {bank} · {year} · p. {page} · {doc_type} · `{filename}`")
            if result.verified:
                st.caption("Automated grounding check: passed")
            else:
                st.caption("Automated grounding check: corrected or insufficient evidence")
        except Exception as exc:
            result_text = f"The RAG service is not ready: {exc}"
            st.error(result_text)
            result = None
        answer_text = result.text if result else result_text
    st.session_state.messages.append({"role": "assistant", "content": answer_text})

