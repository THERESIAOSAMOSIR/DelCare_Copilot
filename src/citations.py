"""ANGGA: ekstraksi sitasi dokumen untuk panel 'Sumber SOP' (M5).

Sumber kebenaran sitasi adalah OBSERVASI tool search_sop_knowledge di trace (bukan teks jawaban),
sehingga panel hanya menampilkan dokumen yang benar-benar diambil dari ChromaDB. Sitasi [doc_id]
yang muncul di jawaban tetapi tidak pernah diambil ditandai sebagai 'tidak terverifikasi'
(mitigasi halusinasi sitasi).

Fungsi di sini murni (tanpa I/O).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# SOP-MED-007, SOP-TRG-001, POL-PDP-012, ...
DOC_ID_RE = re.compile(r"\[([A-Z]{2,5}-[A-Z]{2,5}-\d{2,4})\]")
# Penanda simpul graf M1 yang kadang bocor ke jawaban, mis. [SELESAI_RUJUK_A]
GRAPH_MARKER_RE = re.compile(r"\s?\[[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\]")
MAX_CHUNKS_PER_DOC = 3


@dataclass
class Citation:
    doc_id: str
    title: str = ""
    chunks: list[str] = field(default_factory=list)
    best_score: float = 0.0
    cited: bool = False  # True jika [doc_id] muncul di jawaban akhir

    def to_dict(self) -> dict:
        return {"doc_id": self.doc_id, "title": self.title, "chunks": list(self.chunks),
                "best_score": self.best_score, "cited": self.cited}


def extract_cited_ids(answer: str) -> list[str]:
    """doc_id yang disitasi di jawaban, urut kemunculan, tanpa duplikat."""
    seen: dict[str, None] = {}
    for m in DOC_ID_RE.finditer(answer or ""):
        seen.setdefault(m.group(1), None)
    return list(seen)


def strip_graph_markers(answer: str) -> str:
    """Buang penanda simpul graf internal (mis. [SELESAI_RUJUK_A]) dari jawaban untuk pengguna."""
    return GRAPH_MARKER_RE.sub("", answer or "").strip()


def collect_citations(trace: list[dict], answer: str = "") -> list[Citation]:
    """Kumpulkan dokumen hasil pencarian dari trace; urutkan: disitasi dulu, lalu skor terbaik."""
    cited_ids = set(extract_cited_ids(answer))
    docs: dict[str, Citation] = {}
    for step in trace or []:
        if step.get("action") != "search_sop_knowledge":
            continue
        obs = step.get("observation") or {}
        data = obs.get("data") or {}
        if not obs.get("ok") or data.get("status") != "ACCEPTED":
            continue
        for r in data.get("results") or []:
            doc_id = r.get("doc_id")
            if not doc_id:
                continue
            c = docs.setdefault(doc_id, Citation(doc_id=doc_id))
            c.title = c.title or r.get("title", "")
            chunk = (r.get("chunk") or "").strip()
            if chunk and chunk not in c.chunks and len(c.chunks) < MAX_CHUNKS_PER_DOC:
                c.chunks.append(chunk)
            c.best_score = max(c.best_score, float(r.get("score") or 0.0))
    for c in docs.values():
        c.cited = c.doc_id in cited_ids
    return sorted(docs.values(), key=lambda c: (not c.cited, -c.best_score, c.doc_id))


def find_unverified(answer: str, citations: list[Citation]) -> list[str]:
    """doc_id yang disitasi di jawaban tetapi tidak pernah diambil oleh pencarian."""
    retrieved = {c.doc_id for c in citations}
    return [d for d in extract_cited_ids(answer) if d not in retrieved]
