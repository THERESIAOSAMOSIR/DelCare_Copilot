"""ANGGA: wrapper RAG (ChromaDB M3) + penolakan OOD."""
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, Field

from .common import err, ok, safe, validate

OOD_THRESHOLD = 0.45  # TODO: kalibrasi ulang berdasarkan benchmark
CHROMA_DIR = Path(__file__).resolve().parents[2] / "data" / "chroma_db"  # path absolut


class SearchArgs(BaseModel):
    query: Annotated[str, Field(min_length=3, max_length=300)]
    top_k: Annotated[int, Field(ge=1, le=5)] = 3


@lru_cache(maxsize=1)
def _get_retriever():
    """Dimuat sekali saja karena memuat model embedding cukup lambat."""
    from src.knowledge.retriever import SemanticRetriever
    from src.knowledge.vector_store import DelCareVectorStore

    store = DelCareVectorStore(persist_directory=str(CHROMA_DIR))
    return SemanticRetriever(store, relevance_threshold=OOD_THRESHOLD)


def _search(query: str, top_k: int) -> list[dict]:
    """Mengembalikan list {doc_id, title, chunk, score} urut skor menurun."""
    retriever = _get_retriever()
    if retriever.store.count() == 0:
        raise RuntimeError("chroma_db kosong")
    out = retriever.search(query, top_k=top_k)
    return [
        {
            "doc_id": m["metadata"].get("doc_id", m["chunk_id"]),
            "title": m["metadata"].get("title", ""),
            "chunk": m["text"],
            "score": m["similarity_score"],
        }
        for m in out["matches"]
    ]


@safe
def run(query, top_k=3) -> dict:
    args, e = validate(SearchArgs, query=query, top_k=top_k)
    if e:
        return e
    try:
        results = _search(args.query, args.top_k)
    except RuntimeError:
        return err("INTERNAL_ERROR", "Basis pengetahuan belum terindeks.",
                   "Jalankan: uv run python -m src.cli --index-kb")
    best = results[0]["score"] if results else 0.0
    if best < OOD_THRESHOLD:
        return ok({"status": "REJECTED_OOD", "best_score": best, "results": []})
    return ok({"status": "ACCEPTED", "best_score": best, "results": results},
              sources=sorted({r["doc_id"] for r in results}))
