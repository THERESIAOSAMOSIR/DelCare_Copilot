"""THERESIA: mode demo offline -- memutar ulang rekaman trace M4 (traces/*.json) lewat kontrak event
yang sama dengan agent_stream. Tujuannya: cadangan saat live demo jika kuota Gemini habis atau
jaringan mati, serta pengembangan UI tanpa API key. UI SELALU melabeli mode ini sebagai demo.
"""
from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from difflib import SequenceMatcher
from pathlib import Path

from src import agent_stream, guardrails
from src.ui import render

ROOT = Path(__file__).resolve().parents[2]
MATCH_THRESHOLD = 0.6
MSG_NO_MATCH = ("Mode demo hanya memutar ulang rekaman skenario M4 (klik salah satu contoh "
                "pertanyaan). Jalankan tanpa --demo untuk menjawab pertanyaan bebas.")


def load_recordings(traces_dir: Path = ROOT / "traces") -> list[dict]:
    """Muat rekaman; untuk pertanyaan sama pakai berkas terbaru."""
    latest: dict[str, tuple[str, dict]] = {}
    for p in sorted(Path(traces_dir).glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not all(k in data for k in ("question", "final_answer", "trace")):
            continue
        latest[data["question"]] = (p.name, data)
    return [d for _, d in latest.values()]


def _similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()


class ReplayBackend:
    def __init__(self, traces_dir: Path = ROOT / "traces", token_delay: float = 0.015,
                 step_delay: float = 0.45):
        self.recordings = load_recordings(traces_dir)
        self.token_delay, self.step_delay = token_delay, step_delay

    @property
    def example_questions(self) -> list[str]:
        return [r["question"] for r in self.recordings]

    def match(self, question: str) -> dict | None:
        best, score = None, 0.0
        for r in self.recordings:
            s = _similarity(question, r["question"])
            if s > score:
                best, score = r, s
        return best if score >= MATCH_THRESHOLD else None

    async def health(self) -> dict:
        return {"connected": False, "demo": True, "tools": list(render.ALL_TOOLS), "error": None}

    async def stream(self, question: str, history=None, session_id: str = "-",
                     staff_category: str | None = None) -> AsyncIterator[dict]:
        guard = guardrails.check_input(question)
        if not guard.allowed:
            yield agent_stream.build_final_event(
                answer=guard.refusal, question=guard.cleaned, trace=[], blocked=True,
                flags=guard.flags, timings={"total_ms": 0, "ttft_ms": None, "model_ms": 0,
                                            "tool_ms": 0}, session_id=session_id, log_fn=None)
            return
        rec = self.match(guard.cleaned)
        if rec is None:
            yield agent_stream.build_final_event(
                answer=MSG_NO_MATCH, question=guard.cleaned, trace=[], session_id=session_id,
                timings={"total_ms": 0, "ttft_ms": None, "model_ms": 0, "tool_ms": 0},
                log_fn=None)
            return

        trace, tool_ms = [], 0.0
        for step in rec["trace"]:
            if not step.get("action"):
                trace.append(step)
                continue
            yield {"type": "tool_start", "step": step["step"], "tool": step["action"],
                   "args": step.get("args") or {}}
            await asyncio.sleep(self.step_delay)
            obs = step.get("observation") or {}
            ms = float(step.get("ms") or 250)
            tool_ms += ms
            trace.append({**step, "ms": ms})
            yield {"type": "tool_end", "step": step["step"], "tool": step["action"],
                   "args": step.get("args") or {}, "ok": bool(obs.get("ok")), "ms": ms,
                   "observation": obs}
        answer = rec["final_answer"]
        for word in answer.split(" "):
            yield {"type": "token", "text": word + " "}
            await asyncio.sleep(self.token_delay)
        yield agent_stream.build_final_event(
            answer=answer, question=guard.cleaned, trace=trace, session_id=session_id,
            timings={"total_ms": round(tool_ms), "ttft_ms": None, "model_ms": 0,
                     "tool_ms": round(tool_ms)}, log_fn=None)
