"""Tes pembuat HTML panel dashboard (M5): isi benar dan semua teks di-escape."""
from src.session import Turn
from src.ui import render

OBS_SOP = {"ok": True, "data": {"status": "ACCEPTED", "best_score": 0.77,
                                "results": [{"doc_id": "SOP-MED-007"}]}}
OBS_ERR = {"ok": False, "error_code": "INVALID_ARGUMENT", "message": "kategori salah", "hint": "h"}


def turn(trace, **kw):
    return Turn(question="Apa SOP asma?", answer="jawab", trace=trace,
                timings={"total_ms": 2500, "ttft_ms": 800}, **kw)


def test_trace_memakai_details_summary_thought_trace():
    t = turn([{"step": 1, "thought": "perlu SOP", "action": "search_sop_knowledge",
               "args": {"query": "asma"}, "observation": OBS_SOP, "ms": 320},
              {"step": 2, "thought": "(final)", "action": None, "args": None, "observation": None}])
    html = render.render_trace([render.view_from_turn(1, t)])
    assert "<details" in html and "Thought Trace" in html and "<summary>" in html
    assert "Cari SOP (RAG)" in html and "perlu SOP" in html and "ACCEPTED" in html
    assert "320 ms" in html and "Jawaban akhir" in html and "2.5 s" in html


def test_hanya_giliran_terbaru_yang_terbuka():
    v = [render.view_from_turn(i, turn([])) for i in (1, 2, 3)]
    html = render.render_trace(v)
    assert html.count("<details class=\"dc-turn\" open>") == 1
    assert html.rfind(" open>") > html.find("giliran 2")


def test_trace_kosong_menampilkan_petunjuk():
    assert "Belum ada percakapan" in render.render_trace([])


def test_galat_alat_ditandai_gagal():
    t = turn([{"step": 1, "thought": "", "action": "get_referral_route",
               "args": {"triage_category": "BIRU"}, "observation": OBS_ERR, "ms": 10}])
    html = render.render_trace([render.view_from_turn(1, t)])
    assert "GAGAL" in html and "INVALID_ARGUMENT" in html and "dc-step error" in html


def test_giliran_diblokir_menampilkan_guardrail():
    html = render.render_trace([render.view_from_turn(1, turn([], blocked=True))])
    assert "Guardrail" in html and "DITOLAK" in html


def test_html_berbahaya_di_escape_di_semua_panel():
    xss = '<script>alert(1)</script><img src=x onerror=alert(2)>'
    t = turn([{"step": 1, "thought": xss, "action": "search_sop_knowledge",
               "args": {"query": xss}, "observation": {"ok": False, "error_code": "X",
                                                       "message": xss}, "ms": 1}])
    t.question = xss
    trace = render.render_trace([render.view_from_turn(1, t)])
    src = render.render_sources([{"doc_id": xss, "title": xss, "chunks": [xss],
                                  "best_score": 0.5, "cited": True}], [xss])
    status = render.render_tool_status({"connected": False, "error": xss}, extra_note=xss)
    for html in (trace, src, status):
        assert "<script>" not in html and "<img" not in html
        assert "&lt;script&gt;" in html


def test_sumber_menandai_disitir_dan_skor():
    html = render.render_sources([
        {"doc_id": "SOP-TRG-001", "title": "T", "chunks": ["isi"], "best_score": 0.83,
         "cited": True},
        {"doc_id": "SOP-MED-007", "title": "M", "chunks": [], "best_score": 0.4, "cited": False}])
    assert "DISITIR DI JAWABAN" in html and "DIAMBIL, TIDAK DISITIR" in html
    assert "skor 0.83" in html and "width:83%" in html


def test_sumber_peringatan_sitasi_tak_terverifikasi():
    html = render.render_sources([], ["SOP-FAR-011"])
    assert "SOP-FAR-011" in html and "tidak ditemukan" in html


def test_sumber_kosong_dan_sedang_mencari():
    assert "Belum ada sumber" in render.render_sources([])
    assert "Sedang mencari" in render.render_sources([], searching=True)


def test_potongan_panjang_dipangkas():
    html = render.render_sources([{"doc_id": "A-B-001", "title": "", "chunks": ["x" * 2000],
                                   "best_score": 0.5, "cited": False}])
    assert "…" in html and "x" * 500 not in html


def test_status_alat_semua_alat_dan_statistik():
    html = render.render_tool_status(
        {"connected": True, "tools": list(render.ALL_TOOLS), "ms": 900},
        {"search_sop_knowledge": {"calls": 3, "errors": 1, "last_ms": 250, "state": "error"}},
        running="get_staff_on_duty")
    for name in render.ALL_TOOLS:
        assert render.tool_label(name) in html
    assert "terhubung · 4 alat" in html and "3× · 1 gagal" in html
    assert "BERJALAN" in html and "GAGAL" in html


def test_status_server_terputus_dan_mode_demo():
    assert "terputus" in render.render_tool_status({"connected": False, "error": "mati"})
    assert "Mode demo" in render.render_tool_status({"demo": True})
    assert "belum diperiksa" in render.render_tool_status(None)


def test_ringkasan_observasi_per_alat():
    s = render.summarize_observation
    assert "RS_A" in s("get_referral_route", {"ok": True, "data": {"hospital": "RS_A",
                                                                   "total_cost": 10.0}})
    assert "D1" in s("get_staff_on_duty", {"ok": True, "data": {"doctor": "D1",
                                                                "nurses": ["N2", "N6"]}})
    assert "REJECTED_OOD" in s("search_sop_knowledge", {"ok": True, "data": {
        "status": "REJECTED_OOD", "best_score": 0.36}})


def test_format_waktu_dan_metrik():
    assert render.fmt_ms(250) == "250 ms" and render.fmt_ms(2500) == "2.5 s"
    assert render.fmt_ms(None) == "–"
    html = render.render_metrics({"total_ms": 3200, "ttft_ms": 800, "model_ms": 2000,
                                  "tool_ms": 1200}, 2)
    assert "3.2 s" in html and "token pertama 800 ms" in html and "2 panggilan" in html


def test_header_memuat_disclaimer_dan_mode():
    html = render.render_header("MODE DEMO")
    assert "Keputusan akhir ada pada tenaga medis" in html and "MODE DEMO" in html


def test_pill_status_server_mcp_selalu_informatif():
    assert "MCP terhubung · 4 alat" in render.render_status_pill(
        {"connected": True, "tools": ["a", "b", "c", "d"]})
    assert "MODE DEMO" in render.render_status_pill({"demo": True})
    assert "MCP terputus" in render.render_status_pill({"error": "x"})
    assert "belum diperiksa" in render.render_status_pill({})


def test_pill_meng_escape_label_mode():
    html = render.render_status_pill({}, '"><script>alert(1)</script>')
    assert "<script>" not in html


def test_sapaan_brand_dan_catatan_keselamatan():
    assert "DelCare Copilot" in render.render_brand()
    assert "Halo" in render.render_hello()
    note = render.render_footnote()
    assert "Keputusan akhir ada pada tenaga medis" in note and "tidak mendiagnosis" in note


def test_label_chip_dipendekkan_dan_spasi_dirapikan():
    assert render.short_label("a  b\n c") == "a b c"
    long = render.short_label("x" * 100, limit=20)
    assert len(long) == 20 and long.endswith("…")
