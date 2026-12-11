
from typing import Annotated

from pydantic import BaseModel, Field

from .common import ok, safe, validate

OOD_THRESHOLD = 0.45  # TODO: kalibrasi ulang berdasarkan benchmark


class SearchArgs(BaseModel):
    query: Annotated[str, Field(min_length=3, max_length=300)]
    top_k: Annotated[int, Field(ge=1, le=5)] = 3


def _search(query: str, top_k: int) -> list[dict]:
    """TODO ANGGA: hubungkan ke retriever M3. Wajib mengembalikan list dict:
    {"doc_id", "title", "chunk", "score"} urut skor menurun (score = cosine similarity)."""
    from src.knowledge.retriever import search  # <- sesuaikan nama fungsi/modul aslinya
    raw = search(query, top_k=top_k)
    return [{"doc_id": r["doc_id"], "title": r.get("title", ""), "chunk": r["text"],
             "score": round(float(r["score"]), 4)} for r in raw]  # <- sesuaikan kunci


@safe
def run(query, top_k=3) -> dict:
    args, e = validate(SearchArgs, query=query, top_k=top_k)
    if e:
        return e
    results = _search(args.query, args.top_k)
    best = results[0]["score"] if results else 0.0
    if best < OOD_THRESHOLD:
        return ok({"status": "REJECTED_OOD", "best_score": best, "results": []})
    return ok({"status": "ACCEPTED", "best_score": best, "results": results},
              sources=sorted({r["doc_id"] for r in results}))
