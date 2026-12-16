"""Tes ekstraksi sitasi (M5)."""
import json
from pathlib import Path

from src import citations as c


def sop_obs(*items, status="ACCEPTED", ok=True):
    return {"step": 1, "thought": "", "action": "search_sop_knowledge", "args": {},
            "observation": {"ok": ok, "data": {"status": status, "results": list(items)}}}


def item(doc_id, score, chunk="isi", title="Judul"):
    return {"doc_id": doc_id, "title": title, "chunk": chunk, "score": score}


def test_extract_cited_ids_urut_dan_unik():
    ans = "A [SOP-TRG-001]. B [SOP-MED-007] dan lagi [SOP-TRG-001]. Simpul [SELESAI_RUJUK_A]."
    assert c.extract_cited_ids(ans) == ["SOP-TRG-001", "SOP-MED-007"]


def test_penanda_simpul_graf_dibuang_tapi_sitasi_tetap():
    ans = "Rujuk ke RS_A [SELESAI_RUJUK_A] sesuai [SOP-RUJ-005]."
    out = c.strip_graph_markers(ans)
    assert "SELESAI_RUJUK_A" not in out
    assert "[SOP-RUJ-005]" in out
    assert "RS_A" in out  # nama RS bukan penanda simpul


def test_collect_menggabungkan_chunk_per_dokumen_dan_menandai_cited():
    trace = [sop_obs(item("SOP-MED-007", 0.77, "a"), item("SOP-MED-007", 0.70, "b"),
                     item("SOP-TRG-001", 0.50, "c"))]
    cites = c.collect_citations(trace, "Lihat [SOP-TRG-001].")
    ids = [x.doc_id for x in cites]
    assert ids[0] == "SOP-TRG-001"  # yang disitasi tampil dulu walau skor lebih rendah
    med = next(x for x in cites if x.doc_id == "SOP-MED-007")
    assert med.chunks == ["a", "b"] and med.best_score == 0.77 and not med.cited


def test_ood_dan_galat_tidak_menghasilkan_sitasi():
    assert c.collect_citations([sop_obs(status="REJECTED_OOD")], "x") == []
    assert c.collect_citations([sop_obs(item("SOP-A-001", 0.9), ok=False)], "x") == []


def test_tool_lain_diabaikan():
    trace = [{"step": 1, "action": "get_staff_on_duty", "observation": {"ok": True, "data": {}}}]
    assert c.collect_citations(trace, "") == []


def test_sitasi_tak_terverifikasi_terdeteksi():
    cites = c.collect_citations([sop_obs(item("SOP-MED-007", 0.7))], "[SOP-MED-007] [SOP-FAR-011]")
    assert c.find_unverified("[SOP-MED-007] [SOP-FAR-011]", cites) == ["SOP-FAR-011"]


def test_batas_chunk_per_dokumen():
    items = [item("SOP-MED-007", 0.5 + i / 100, chunk=f"c{i}") for i in range(6)]
    cites = c.collect_citations([sop_obs(*items)], "")
    assert len(cites[0].chunks) == c.MAX_CHUNKS_PER_DOC


def test_trace_asli_m4_s1_menghasilkan_sitasi_valid():
    path = Path(__file__).resolve().parents[1] / "traces" / "S1_multilangkah_115029.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    cites = c.collect_citations(data["trace"], data["final_answer"])
    assert {x.doc_id for x in cites} >= {"SOP-TRG-001", "SOP-MED-007"}
    assert any(x.cited for x in cites)
    assert "[SELESAI_RUJUK_A]" not in c.strip_graph_markers(data["final_answer"])
