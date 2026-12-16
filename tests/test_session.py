"""Tes manajemen sesi multi-turn (M5)."""
import copy

from src import session as s


def turn(q, a, **kw):
    return s.Turn(question=q, answer=a, **kw)


def test_dua_sesi_terisolasi():
    a, b = s.SessionState(), s.SessionState()
    a.add_turn(turn("q1", "a1"))
    assert b.turns == [] and a.session_id != b.session_id


def test_salinan_dalam_tidak_berbagi_riwayat():
    a = s.SessionState()
    b = copy.deepcopy(a)
    a.add_turn(turn("q", "a"))
    assert b.turns == []


def test_memori_hanya_giliran_bermakna():
    st = s.SessionState()
    st.add_turn(turn("q1", "a1"))
    st.add_turn(turn("jahat", "ditolak", blocked=True))
    st.add_turn(turn("q2", "", error="timeout"))
    st.add_turn(turn("q3", "a3"))
    assert st.memory_pairs() == [("q1", "a1"), ("q3", "a3")]


def test_memori_dibatasi_jumlah_giliran():
    st = s.SessionState()
    for i in range(s.MAX_MEMORY_TURNS + 4):
        st.add_turn(turn(f"q{i}", f"a{i}"))
    pairs = st.memory_pairs()
    assert len(pairs) == s.MAX_MEMORY_TURNS
    assert pairs[-1] == (f"q{s.MAX_MEMORY_TURNS + 3}", f"a{s.MAX_MEMORY_TURNS + 3}")


def test_memori_dibatasi_karakter_dengan_membuang_yang_terlama():
    st = s.SessionState()
    st.add_turn(turn("lama", "x" * (s.MAX_MEMORY_CHARS - 10)))
    st.add_turn(turn("baru", "y" * 100))
    pairs = st.memory_pairs()
    assert pairs == [("baru", "y" * 100)]


def test_riwayat_tersimpan_dibatasi():
    st = s.SessionState()
    for i in range(s.MAX_STORED_TURNS + 5):
        st.add_turn(turn(f"q{i}", "a"))
    assert len(st.turns) == s.MAX_STORED_TURNS
    assert st.turns[-1].question == f"q{s.MAX_STORED_TURNS + 4}"


def test_statistik_tool_dan_reset():
    st = s.SessionState()
    st.record_tool("search_sop_knowledge", True, 120.0)
    st.record_tool("search_sop_knowledge", False, 80.0)
    stat = st.tool_stats["search_sop_knowledge"]
    assert stat["calls"] == 2 and stat["errors"] == 1 and stat["state"] == "error"
    lama = st.session_id
    st.add_turn(turn("q", "a"))
    st.reset()
    assert st.turns == [] and st.tool_stats == {} and st.session_id != lama


def test_permintaan_hentikan_terlihat_dari_salinan_sesi():
    a = s.SessionState()
    salinan = copy.deepcopy(a)   # Gradio dapat menyalin State antar-event
    salinan.stop_requested = True
    assert a.stop_requested is True
    a.stop_requested = False
    assert salinan.stop_requested is False


def test_hentikan_satu_sesi_tidak_memengaruhi_sesi_lain():
    a, b = s.SessionState(), s.SessionState()
    a.stop_requested = True
    assert b.stop_requested is False
    a.reset()
    assert a.stop_requested is False
