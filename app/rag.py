from __future__ import annotations

import json
import re
from dataclasses import dataclass

import chromadb
from openai import OpenAI

from app.config import settings
from app.prompts import PLANNER_PROMPT, SYSTEM_PROMPT, VERIFIER_PROMPT


@dataclass
class Answer:
    text: str
    sources: list[dict]
    verified: bool


class BankRAG:
    def __init__(self) -> None:
        self.openai = OpenAI()
        chroma = chromadb.PersistentClient(path=str(settings.chroma_dir))
        self.collection = chroma.get_collection(settings.collection_name)

    def _json_response(self, system: str, user: str) -> dict:
        response = self.openai.responses.create(
            model=settings.chat_model,
            input=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0,
            text={"format": {"type": "json_object"}},
        )
        return json.loads(response.output_text)

    def plan(self, question: str) -> dict:
        return self._json_response(PLANNER_PROMPT, question)

    @staticmethod
    def normalize_bank(value: str) -> str | None:
        key = re.sub(r"[^a-z]", "", value.lower())
        aliases = {
            "sbi": "State Bank of India",
            "statebankofindia": "State Bank of India",
            "icici": "ICICI Bank",
            "icicibank": "ICICI Bank",
            "icicibanklimited": "ICICI Bank",
            "hdfc": "HDFC Bank",
            "hdfcbank": "HDFC Bank",
            "hdfcbanklimited": "HDFC Bank",
        }
        return aliases.get(key)

    @staticmethod
    def normalize_year(value: str) -> str | None:
        years = re.findall(r"20\d{2}", value)
        if not years:
            return None
        start = int(years[0])
        end = int(years[1]) if len(years) > 1 else start + 1
        if end == start:
            end += 1
        return f"FY{start}-{end % 100:02d}"

    def retrieve(self, question: str, plan: dict) -> list[dict]:
        banks = list(dict.fromkeys(filter(None, (self.normalize_bank(b) for b in plan.get("banks", [])))))
        years = list(dict.fromkeys(filter(None, (self.normalize_year(y) for y in plan.get("financial_years", [])))))
        queries = list(plan.get("queries") or [question])
        metrics = plan.get("metrics", [])
        for bank in banks or [""]:
            for year in years:
                end_year = 2000 + int(year[-2:])
                for metric in metrics or [question]:
                    queries.append(f"{bank} {metric} as at March 31 {end_year} year ended March 31 {end_year}")
        queries = list(dict.fromkeys(queries))
        where_parts = []
        if banks:
            where_parts.append({"bank": {"$in": banks}})
        if years:
            where_parts.append({"financial_year": {"$in": years}})
        where = None if not where_parts else where_parts[0] if len(where_parts) == 1 else {"$and": where_parts}

        seen: dict[str, dict] = {}
        per_query = max(4, settings.top_k // max(1, len(queries)))
        for query in queries[:8]:
            embedding = self.openai.embeddings.create(model=settings.embedding_model, input=[query]).data[0].embedding
            kwargs = {"query_embeddings": [embedding], "n_results": per_query, "include": ["documents", "metadatas", "distances"]}
            if where:
                kwargs["where"] = where
            result = self.collection.query(**kwargs)
            for doc_id, document, metadata, distance in zip(result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]):
                row = {"id": doc_id, "text": document, "metadata": metadata, "distance": distance}
                if doc_id not in seen or distance < seen[doc_id]["distance"]:
                    seen[doc_id] = row
        return sorted(seen.values(), key=lambda row: row["distance"])[: settings.top_k]

    @staticmethod
    def format_context(chunks: list[dict]) -> str:
        blocks, size = [], 0
        for number, chunk in enumerate(chunks, start=1):
            m = chunk["metadata"]
            block = f'<source id="S{number}" bank="{m["bank"]}" fy="{m["financial_year"]}" page="{m["page"]}" document_type="{m["document_type"]}" file="{m["source_file"]}">\n{chunk["text"]}\n</source>'
            if size + len(block) > settings.max_context_chars:
                break
            blocks.append(block)
            size += len(block)
        return "\n\n".join(blocks)

    def answer(self, question: str, history: list[dict] | None = None) -> Answer:
        plan = self.plan(question)
        chunks = self.retrieve(question, plan)
        if not chunks:
            return Answer("I could not find sufficient evidence in the available reports to answer this reliably.", [], False)
        context = self.format_context(chunks)
        recent = (history or [])[-6:]
        prompt = f"Conversation for reference:\n{json.dumps(recent, ensure_ascii=False)}\n\nRETRIEVED CONTEXT:\n{context}\n\nUSER QUESTION:\n{question}"
        response = self.openai.responses.create(
            model=settings.chat_model,
            input=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}],
            temperature=0,
        )
        draft = response.output_text
        review = self._json_response(VERIFIER_PROMPT, f"CONTEXT:\n{context}\n\nQUESTION:\n{question}\n\nDRAFT:\n{draft}")
        passed = review.get("status") == "PASS"
        text = draft if passed else review.get("corrected_answer") or "I could not find sufficient evidence in the available reports to answer this reliably."
        sources = [chunk["metadata"] for chunk in chunks]
        return Answer(text, sources, passed)
