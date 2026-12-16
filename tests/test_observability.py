"""Tes log observabilitas (M5)."""
from src import observability as obs


def test_record_tidak_menyimpan_teks_pertanyaan():
    rec = obs.build_record(session_id="abc", question="Nama saya Budi, asma saya kambuh",
                           answer="jawaban", trace=[], timings={"total_ms": 10})
    flat = str(rec)
    assert "Budi" not in flat and "asma" not in flat
    assert rec["q_len"] == len("Nama saya Budi, asma saya kambuh")
    assert len(rec["q_hash"]) == 8


def test_log_dan_baca_kembali(tmp_path):
    p = tmp_path / "sub" / "log.jsonl"
    trace = [{"step": 1, "action": "search_sop_knowledge", "ms": 120,
              "observation": {"ok": True}},
             {"step": 2, "action": None, "observation": None}]
    rec = obs.build_record(session_id="s", question="q", answer="a", trace=trace,
                           timings={"total_ms": 500}, cited_ids=["SOP-MED-007"])
    assert obs.log_turn(rec, p) is True
    assert obs.log_turn(rec, p) is True
    rows = obs.read_log(p)
    assert len(rows) == 2
    assert rows[0]["tools"] == [{"name": "search_sop_knowledge", "ok": True, "ms": 120}]
    assert rows[0]["cited"] == ["SOP-MED-007"]


def test_gagal_tulis_tidak_melempar(tmp_path):
    folder_bukan_file = tmp_path / "x"
    folder_bukan_file.mkdir()
    assert obs.log_turn({"a": 1}, folder_bukan_file) is False


def test_baris_rusak_dilewati(tmp_path):
    p = tmp_path / "log.jsonl"
    p.write_text('{"ok": 1}\nBUKAN JSON\n{"ok": 2}\n', encoding="utf-8")
    assert [r["ok"] for r in obs.read_log(p)] == [1, 2]
