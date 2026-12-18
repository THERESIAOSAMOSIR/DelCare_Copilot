"""THERESIA: logika giliran chat -> pembaruan UI (M5). Tanpa ketergantungan pada Gradio sehingga
bisa diuji. Fungsi handle_turn mengonsumsi event dari agent_stream (atau replay) dan meng-yield
dict pembaruan; layout.py yang memetakannya ke komponen Gradio.
"""
from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import AsyncIterator, Callable
from typing import Any

from src.session import STOP_ERROR, SessionState, Turn
from src.ui import render

StreamFactory = Callable[[str, list, str, str | None], AsyncIterator[dict]]
CURSOR = " ▌"
THROTTLE_S = 0.04   # batasi frekuensi pembaruan token agar UI tidak kebanjiran
STOP_POLL_S = 0.2   # seberapa sering flag Hentikan diperiksa saat menunggu event


class _Stopped(Exception):
    """Pengguna menekan Hentikan."""


def user_msg(text: str) -> dict:
    return {"role": "user", "content": text}


def bot_msg(text: str) -> dict:
    return {"role": "assistant", "content": text}


async def _events(stream: Any, session: SessionState) -> AsyncIterator[dict]:
    """Iterasi event agen sambil memantau tombol Hentikan, bahkan saat agen sedang menunggu
    model/alat (tanpa event). Melempar _Stopped bila dihentikan."""
    it = stream.__aiter__()
    task: asyncio.Future | None = None
    try:
        while True:
            if session.stop_requested:   # cek di antara event (aliran cepat)
                raise _Stopped
            task = asyncio.ensure_future(it.__anext__())
            while not task.done():
                await asyncio.wait({task}, timeout=STOP_POLL_S)
                if session.stop_requested and not task.done():
                    task.cancel()
                    await asyncio.wait({task})
                    raise _Stopped
            try:
                ev = task.result()
            except StopAsyncIteration:
                return
            yield ev
    finally:
        if task is not None and not task.done():
            task.cancel()
        aclose = getattr(it, "aclose", None)
        if aclose is not None:
            with contextlib.suppress(Exception):
                await aclose()


def _views(session: SessionState, live: dict | None) -> list[dict]:
    views = [render.view_from_turn(i + 1, t) for i, t in enumerate(session.turns)]
    if live:
        views.append(live)
    return views


def _update(chat, session, live, citations, unverified, health, running, timings=None,
            busy=False, searching=False, note="") -> dict:
    n_tools = sum(1 for s in (live or {}).get("steps", []) if s.get("tool"))
    if timings is not None and not n_tools and session.turns:
        n_tools = sum(1 for t in session.turns[-1].trace if t.get("action"))
    return {
        "chat": list(chat),
        "trace_html": render.render_trace(_views(session, live)),
        "sources_html": render.render_sources(citations, unverified, searching=searching),
        "status_html": render.render_tool_status(health, session.tool_stats, running, note),
        "metrics_html": render.render_metrics(timings, n_tools),
        "n_trace": n_tools,
        "n_sources": len(citations),
        "busy": busy,
    }


async def handle_turn(message: str, chat: list[dict] | None, session: SessionState,
                      stream_factory: StreamFactory, health: dict | None = None,
                      staff_category: str | None = None,
                      throttle: float = THROTTLE_S) -> AsyncIterator[dict]:
    chat = list(chat or [])
    message = (message or "").strip()
    if not message or session.busy:
        yield _update(chat, session, None, [], [], health, None)
        return

    session.busy = True
    session.stop_requested = False
    index = len(session.turns) + 1
    live = {"index": index, "question": message, "steps": [], "done": False, "timings": {}}
    chat = chat + [user_msg(message), bot_msg("Menyiapkan jawaban…")]
    buf, running, last_push = "", None, 0.0
    citations: list[dict] = []
    unverified: list[str] = []
    cur_step: dict | None = None
    final: dict | None = None

    try:
        yield _update(chat, session, live, citations, unverified, health, None, busy=True,
                      searching=False)
        history = session.memory_pairs()
        stream = stream_factory(message, history, session.session_id, staff_category)
        async for ev in _events(stream, session):
            kind = ev.get("type")
            push = True
            if kind == "status":
                chat[-1] = bot_msg(f"{ev['message']}")
            elif kind == "token":
                buf += ev["text"]
                chat[-1] = bot_msg(buf + CURSOR)
                now = time.monotonic()
                push = (now - last_push) >= throttle
                last_push = now if push else last_push
            elif kind == "thought":
                if cur_step is None:
                    cur_step = {"step": ev["step"], "tool": None, "state": "idle"}
                cur_step["thought"] = ev["text"]
                buf = ""
                chat[-1] = bot_msg("Menimbang langkah berikutnya…")
            elif kind == "tool_start":
                running = ev["tool"]
                step = {"step": ev["step"], "tool": ev["tool"], "args": ev["args"],
                        "state": "running", "ms": None, "obs": None,
                        "thought": (cur_step or {}).get("thought", "")}
                live["steps"].append(step)
                cur_step = None
                buf = ""
                chat[-1] = bot_msg(f"Memanggil **{render.tool_label(ev['tool'])}**…")
            elif kind == "tool_end":
                running = None
                for s in reversed(live["steps"]):
                    if s.get("tool") == ev["tool"] and s["state"] == "running":
                        s.update(state="ok" if ev["ok"] else "error", ms=ev["ms"],
                                 obs=ev["observation"])
                        break
                session.record_tool(ev["tool"], ev["ok"], ev["ms"])
                if ev["tool"] == "search_sop_knowledge" and ev["ok"]:
                    d = (ev["observation"].get("data") or {})
                    citations = [{"doc_id": r["doc_id"], "title": r.get("title", ""),
                                  "chunks": [r.get("chunk", "")], "best_score": r.get("score", 0),
                                  "cited": False} for r in (d.get("results") or [])]
                chat[-1] = bot_msg("Menyusun jawaban…")
            elif kind == "error":
                chat[-1] = bot_msg(f"{ev['message']}")
            elif kind == "final":
                final = ev
                push = False
            if push:
                yield _update(chat, session, live, citations, unverified, health, running,
                              busy=True, searching=running == "search_sop_knowledge")
    except _Stopped:
        partial = [{"step": s["step"], "thought": s.get("thought", ""), "action": s["tool"],
                    "args": s.get("args"), "ms": s.get("ms"),
                    "observation": s.get("obs") or {"ok": False, "error_code": "DIHENTIKAN",
                                                    "message": "dihentikan sebelum selesai"}}
                   for s in live["steps"]]
        final = {"answer": "", "question": message, "trace": partial, "citations": citations,
                 "unverified": [], "timings": {}, "blocked": False, "error": STOP_ERROR,
                 "stopped_text": buf}
    except Exception as e:  # noqa: BLE001  (UI tidak boleh crash karena satu giliran)
        final = {"answer": "Terjadi gangguan saat memproses pertanyaan. Silakan coba lagi.",
                 "question": message, "trace": [], "citations": [], "unverified": [],
                 "timings": {}, "blocked": False, "error": f"{type(e).__name__}: {e}"[:200]}
    finally:
        session.busy = False
        session.stop_requested = False

    if final is None:  # aliran berakhir tanpa event final (mis. dibatalkan)
        chat[-1] = bot_msg(buf or "Pemrosesan dihentikan.")
        yield _update(chat, session, None, citations, unverified, health, None, busy=False)
        return

    answer = final["answer"]
    if final.get("error") == STOP_ERROR:
        chat[-1] = bot_msg((final.get("stopped_text") or "").strip()
                           + "\n\n_(dihentikan oleh pengguna)_")
    else:
        chat[-1] = bot_msg(("" if final.get("error") else "") + answer)
    session.add_turn(Turn(
        question=final.get("question") or message, answer=answer, trace=final.get("trace", []),
        citations=final.get("citations", []), unverified=final.get("unverified", []),
        timings=final.get("timings", {}), blocked=bool(final.get("blocked")),
        error=final.get("error")))
    yield _update(chat, session, None, final.get("citations", []), final.get("unverified", []),
                  health, None, timings=final.get("timings", {}), busy=False)


def reset_outputs(session: SessionState, health: dict | None) -> dict:
    session.reset()
    return _update([], session, None, [], [], health, None)


def restore_outputs(chat: list[dict], session: SessionState, health: dict | None,
                    citations: list[dict] | None = None,
                    unverified: list[str] | None = None,
                    timings: dict | None = None,
                    n_tools: int = 0) -> dict:
    """Bangun ulang tampilan UI saat pengguna memilih sesi lama dari sidebar riwayat."""
    views = _views(session, None)
    return {
        "chat": list(chat),
        "trace_html": render.render_trace(views),
        "sources_html": render.render_sources(citations or [], unverified or []),
        "status_html": render.render_tool_status(health, session.tool_stats, None),
        "metrics_html": render.render_metrics(timings, n_tools),
        "n_trace": n_tools,
        "n_sources": len(citations or []),
        "busy": False,
    }