"""ENJEL: manajemen sesi multi-turn (M5).

Satu SessionState = satu pengguna/tab browser. Gradio menyalin gr.State per sesi, sehingga riwayat
tidak bocor antar-pengguna. Yang disimpan ke memori model hanya PASANGAN (pertanyaan, jawaban
akhir) -- bukan seluruh rantai tool-call -- agar konteks tetap kecil dan murah, dan tidak membawa
thought-signature Gemini lintas giliran.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field

MAX_MEMORY_TURNS = 6        # giliran terakhir yang dikirim kembali ke model
MAX_MEMORY_CHARS = 6000     # batas keras total karakter memori
MAX_STORED_TURNS = 50       # batas riwayat tampilan agar sesi panjang tidak membengkak
_STOP_REQUESTS: set[str] = set()
STOP_ERROR = "Dihentikan pengguna"   # nilai Turn.error untuk giliran yang dihentikan manual


@dataclass
class Turn:
    question: str
    answer: str = ""
    trace: list[dict] = field(default_factory=list)
    citations: list[dict] = field(default_factory=list)
    unverified: list[str] = field(default_factory=list)
    timings: dict = field(default_factory=dict)
    blocked: bool = False
    error: str | None = None


@dataclass
class SessionState:
    session_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    turns: list[Turn] = field(default_factory=list)
    tool_stats: dict[str, dict] = field(default_factory=dict)
    busy: bool = False   # True selama satu giliran berjalan; mencegah kirim ganda

    # ----- permintaan Hentikan -----
    # Disimpan di registri tingkat-modul berkunci session_id (bukan di objek ini): Gradio dapat
    # menyalin objek State antar-event, sehingga flag pada objek bisa tidak terlihat oleh handler
    # giliran yang sedang berjalan, sedangkan session_id selalu sama.
    @property
    def stop_requested(self) -> bool:
        return self.session_id in _STOP_REQUESTS

    @stop_requested.setter
    def stop_requested(self, value: bool) -> None:
        if value:
            _STOP_REQUESTS.add(self.session_id)
        else:
            _STOP_REQUESTS.discard(self.session_id)

    # ----- memori untuk model -----
    def memory_pairs(self) -> list[tuple[str, str]]:
        """Pasangan (pertanyaan, jawaban) untuk dikirim ulang ke model, terbaru paling akhir.
        Giliran yang diblokir guardrail atau galat tidak ikut (tidak ada jawaban bermakna)."""
        usable = [t for t in self.turns if t.answer and not t.blocked and not t.error]
        pairs = [(t.question, t.answer) for t in usable[-MAX_MEMORY_TURNS:]]
        while pairs and sum(len(q) + len(a) for q, a in pairs) > MAX_MEMORY_CHARS:
            pairs.pop(0)  # buang yang terlama dulu
        return pairs

    # ----- pencatatan -----
    def add_turn(self, turn: Turn) -> None:
        self.turns.append(turn)
        if len(self.turns) > MAX_STORED_TURNS:
            del self.turns[: len(self.turns) - MAX_STORED_TURNS]

    def record_tool(self, name: str, ok: bool, ms: float | None) -> None:
        s = self.tool_stats.setdefault(name, {"calls": 0, "errors": 0, "last_ms": None,
                                              "state": "idle"})
        s["calls"] += 1
        s["errors"] += 0 if ok else 1
        s["last_ms"] = ms
        s["state"] = "ok" if ok else "error"

    def reset(self) -> None:
        """Mulai percakapan baru (tombol 'Percakapan baru'); session_id diganti."""
        self.session_id = uuid.uuid4().hex
        self.turns.clear()
        self.tool_stats.clear()
        self.busy = False
        self.stop_requested = False
