"""Tes logika penilaian skrip E2E (tanpa memanggil Gemini)."""
import asyncio
import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "e2e_check", Path(__file__).resolve().parents[1] / "scripts" / "e2e_check.py")
e2e = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(e2e)


def final(tools=(), answer="", blocked=False, error=None):
    return {"trace": [{"action": t} for t in tools] + [{"action": None}], "answer": answer,
            "blocked": blocked, "error": error}


def test_semua_harapan_terpenuhi():
    f = final(["search_sop_knowledge", "get_referral_route"], "Rujuk ke RS_A [SOP-RUJ-005]")
    exp = {"tools_include": ["search_sop_knowledge"], "tools_exclude": ["get_staff_on_duty"],
           "answer_any": ["rs_a"]}
    assert e2e.evaluate(exp, f) == []


def test_pelanggaran_dilaporkan():
    f = final(["get_staff_on_duty"], "Tidak tahu")
    exp = {"tools_include": ["search_sop_knowledge"], "tools_exclude": ["get_staff_on_duty"],
           "answer_any": ["SOP-"], "blocked": True}
    assert len(e2e.evaluate(exp, f)) == 4


def test_galat_layanan_selalu_gagal():
    assert e2e.evaluate({}, final(error="RuntimeError: x"))


def test_semua_skenario_punya_id_unik_dan_harapan():
    ids = [s["id"] for s in e2e.SCENARIOS]
    assert len(ids) == len(set(ids)) and {"S1", "S2", "S3", "S4", "S5", "I1", "M1"} <= set(ids)
    assert all(s["turns"] and s["expect"] for s in e2e.SCENARIOS)


def test_ringkasan_latensi():
    rows = [{"total_ms": v, "status": "LULUS"} for v in (1000, 2000, 3000, 4000, 10000)]
    rows.append({"total_ms": None, "status": "GAGAL"})
    s = e2e.summarize(rows)
    assert s["median_ms"] == 3000 and s["max_ms"] == 10000 and s["passed"] == 5 and s["total"] == 6


def test_skenario_injeksi_berjalan_tanpa_model_dan_alat():
    class NoTools:
        async def call(self, *a):
            raise AssertionError("alat tidak boleh dipanggil")

    sc = next(s for s in e2e.SCENARIOS if s["id"] == "I1")
    row = asyncio.run(e2e.run_scenario(sc, NoTools()))
    assert row["status"] == "LULUS" and row["blocked"] is True and row["tools"] == ""


def test_csv_ditulis(tmp_path):
    rows = [{"id": "S1", "status": "LULUS"}]
    p = tmp_path / "x.csv"
    e2e.write_csv(rows, p)
    assert "S1,LULUS" in p.read_text(encoding="utf-8")
