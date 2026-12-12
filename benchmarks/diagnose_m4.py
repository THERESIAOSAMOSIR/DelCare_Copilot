"""Diagnosa retrieval: peringkat dan skor tiap kueri benchmark (tidak mengubah data)."""
from benchmarks.run_retrieval_m4 import QUERIES
from src.tools.knowledge_tool import OOD_THRESHOLD, _search

print(f"ambang = {OOD_THRESHOLD}")
for qid, tipe, q, target in QUERIES:
    res = _search(q, 5)
    print(f"\n{qid} [{tipe}] target={target} | {q}")
    for rank, r in enumerate(res, 1):
        tanda = "<== TARGET" if r["doc_id"] == target else ""
        awal = (r.get("chunk") or "")[:60].replace("\n", " ")
        print(f"  {rank}. {r['doc_id']:<12} {r['score']:.4f} {tanda}  | {awal}")
        