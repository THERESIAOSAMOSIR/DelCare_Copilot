"""ENJEL: agen ReAct dengan STREAMING asinkron untuk antarmuka Gradio (M5).

Berbeda dari agent_core.run_agent (mengembalikan hasil sekaligus), run_agent_stream adalah
async generator yang meng-yield event selagi agen bekerja, sehingga UI bisa menampilkan token,
status alat, dan jejak penalaran secara langsung. Logika ReAct, batas iterasi, batas percobaan
ulang per alat, system prompt, dan deklarasi alat memakai ulang agent_core (satu sumber kebenaran).

Kontrak event (lihat docs/m5_event_contract.md):
  {"type": "status",     "message": str}
  {"type": "token",      "text": str}                       potongan teks yang sedang mengalir
  {"type": "thought",    "step": int, "text": str}     teks tadi ternyata Thought, bukan jawaban
  {"type": "tool_start", "step": int, "tool": str, "args": dict}
  {"type": "tool_end",   "step": int, "tool": str, "args": dict, "ok": bool, "ms": float,
                         "observation": dict}
  {"type": "error",      "message": str}                    galat yang sudah ramah pengguna
  {"type": "final",      "answer": str, "question": str, "citations": [..], "unverified": [..],
                         "trace": [..], "iterations": int, "timings": {..}, "blocked": bool,
                         "error": str | None, "flags": [..]}      SELALU event terakhir
"""
from __future__ import annotations

import asyncio
import contextlib
import os
import time
from collections.abc import AsyncIterator, Callable
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

from src import agent_core, citations, guardrails, observability

MEMORY_NOTE = (
    "\nRIWAYAT: pesan sebelumnya adalah percakapan yang sama. Pakai untuk memahami rujukan "
    "seperti 'tadi' atau 'RS itu', tetapi untuk klaim klinis BARU tetap panggil "
    "search_sop_knowledge dan sitasi [doc_id]."
)
SYSTEM_PROMPT_M5 = agent_core.SYSTEM_PROMPT + MEMORY_NOTE + guardrails.GUARD_SYSTEM_SUFFIX

MODEL_RETRIES = 3
RETRY_BASE_DELAY = 4.0   # detik; dikali nomor percobaan
VALID_CATEGORIES = ("HIJAU", "KUNING", "MERAH")

MSG_NO_KEY = "GEMINI_API_KEY belum diatur. Salin .env.example menjadi .env lalu isi kuncinya."
MSG_QUOTA = ("Layanan model sedang penuh (batas kuota). Tunggu sekitar satu menit lalu coba lagi.")
MSG_GENERIC = ("Terjadi gangguan pada layanan model. Silakan coba lagi sebentar lagi; "
               "jika berulang, hubungi petugas klinik.")
MSG_EMPTY = ("Maaf, saya tidak dapat menyusun jawaban untuk pertanyaan ini. "
             "Silakan ubah pertanyaan atau konsultasikan langsung dengan tenaga medis.")

ModelStream = Callable[[list, Any], AsyncIterator[Any]]


class MissingApiKey(RuntimeError):
    pass


_client: Any = None


def _get_client():
    global _client
    if _client is None:
        load_dotenv(agent_core.ROOT / ".env")
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise MissingApiKey(MSG_NO_KEY)
        _client = genai.Client(api_key=key)
    return _client


async def gemini_stream(contents: list, config: Any) -> AsyncIterator[Any]:
    """Pembungkus streaming Gemini (async). Diganti model palsu pada tes."""
    stream = await _get_client().aio.models.generate_content_stream(
        model=agent_core.MODEL, contents=contents, config=config)
    async for chunk in stream:
        yield chunk


def _build_config() -> Any:
    return types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT_M5, temperature=0,
        tools=[types.Tool(function_declarations=agent_core.TOOL_DECLS)],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))


def _is_retryable(e: Exception) -> bool:
    if isinstance(e, MissingApiKey):
        return False
    code = getattr(e, "code", None) or getattr(e, "status_code", None)
    if code in (429, 500, 502, 503, 504):
        return True
    low = str(e).lower()
    return any(k in low for k in ("429", "resource_exhausted", "503", "unavailable", "timeout",
                                  "deadline", "overloaded"))


def _friendly_error(e: Exception) -> str:
    if isinstance(e, MissingApiKey):
        return MSG_NO_KEY
    low = str(e).lower()
    if "429" in low or "resource_exhausted" in low or "quota" in low:
        return MSG_QUOTA
    return MSG_GENERIC


class _StepBuffer:
    """Mengumpulkan potongan stream satu panggilan model menjadi satu Content utuh.
    Teks digabung; bagian function_call beserta thought_signature Gemini dipertahankan."""

    def __init__(self) -> None:
        self.parts: list[Any] = []
        self.calls: list[Any] = []
        self._text: list[str] = []
        self._sig: Any = None

    def add_text(self, text: str, sig: Any = None) -> None:
        self._text.append(text)
        self._sig = sig or self._sig

    def _flush_text(self) -> None:
        if self._text:
            self.parts.append(types.Part(text="".join(self._text), thought_signature=self._sig))
            self._text, self._sig = [], None

    def add_call(self, part: Any) -> None:
        self._flush_text()
        fc = part.function_call
        if not isinstance(part, types.Part):
            call = types.FunctionCall(name=fc.name, args=dict(fc.args or {}))
            part = types.Part(function_call=call)
        self.parts.append(part)
        self.calls.append(fc)

    @property
    def text(self) -> str:
        done = "".join(p.text for p in self.parts if getattr(p, "text", None))
        return (done + "".join(self._text)).strip()

    def content(self) -> Any:
        self._flush_text()
        return types.Content(role="model", parts=self.parts)


def _chunk_parts(chunk: Any) -> list[Any]:
    cands = getattr(chunk, "candidates", None) or []
    if not cands:
        return []
    return list(getattr(getattr(cands[0], "content", None), "parts", None) or [])


def _user_content(text: str) -> Any:
    return types.Content(role="user", parts=[types.Part.from_text(text=text)])


def _build_contents(history, wrapped_question: str, staff_category: str | None) -> list:
    contents: list = []
    for q, a in history or []:
        contents.append(_user_content(guardrails.wrap_user_input(guardrails.sanitize(q))))
        contents.append(types.Content(role="model", parts=[types.Part.from_text(text=a)]))
    parts = []
    if staff_category in VALID_CATEGORIES:
        parts.append(types.Part.from_text(text=(
            "KONTEKS PETUGAS (dipilih lewat antarmuka, bukan dari teks pengguna): tenaga medis "
            f"telah menetapkan kategori {staff_category}.")))
    parts.append(types.Part.from_text(text=wrapped_question))
    contents.append(types.Content(role="user", parts=parts))
    return contents


def build_final_event(*, answer: str, question: str, trace: list[dict], timings: dict,
                 blocked: bool = False, error: str | None = None, flags=(),
                 session_id: str = "-", log_fn: Callable | None = None) -> dict:
    clean = citations.strip_graph_markers(answer)
    cites = citations.collect_citations(trace, clean)
    unverified = citations.find_unverified(clean, cites)
    event = {
        "type": "final", "answer": clean, "question": question,
        "citations": [c.to_dict() for c in cites], "unverified": unverified,
        "trace": trace, "iterations": len(trace), "timings": timings, "blocked": blocked,
        "error": error, "flags": list(flags),
    }
    if log_fn is not None:
        with contextlib.suppress(Exception):  # log tidak boleh merusak jawaban
            log_fn(observability.build_record(
                session_id=session_id, question=question, answer=clean, trace=trace,
                timings=timings, blocked=blocked, flags=flags, error=error,
                cited_ids=[c.doc_id for c in cites if c.cited]))
    return event


async def run_agent_stream(
    question: str,
    tools: Any,
    history: list[tuple[str, str]] | None = None,
    *,
    session_id: str = "-",
    staff_category: str | None = None,
    model_stream: ModelStream | None = None,
    log_fn: Callable | None = observability.log_turn,
    clock: Callable[[], float] = time.perf_counter,
) -> AsyncIterator[dict]:
    """Jalankan satu giliran ReAct dan yield event. Event terakhir selalu bertipe 'final'."""
    model_stream = model_stream or gemini_stream
    t_start = clock()
    timings: dict = {"ttft_ms": None, "model_ms": 0.0, "tool_ms": 0.0, "total_ms": 0.0}
    trace: list[dict] = []

    def finish(answer, *, q="", blocked=False, error=None, flags=()):
        timings["total_ms"] = round((clock() - t_start) * 1000, 1)
        timings["model_ms"] = round(timings["model_ms"], 1)
        timings["tool_ms"] = round(timings["tool_ms"], 1)
        return build_final_event(answer=answer, question=q, trace=trace, timings=timings,
                            blocked=blocked, error=error, flags=flags, session_id=session_id,
                            log_fn=log_fn)

    guard = guardrails.check_input(question)
    if not guard.allowed:
        yield finish(guard.refusal, q=guard.cleaned, blocked=True, flags=guard.flags)
        return

    q = guard.cleaned
    try:
        contents = _build_contents(history, guard.wrapped, staff_category)
        config = _build_config()
        tool_errors: dict[str, int] = {}
        answer: str | None = None

        for step in range(1, agent_core.MAX_ITER + 1):
            buf = _StepBuffer()
            t_model = clock()
            for attempt in range(MODEL_RETRIES):
                buf, got_chunk = _StepBuffer(), False
                try:
                    async for chunk in model_stream(contents, config):
                        got_chunk = True
                        for part in _chunk_parts(chunk):
                            if getattr(part, "function_call", None):
                                buf.add_call(part)
                            elif (getattr(part, "text", None)
                                  and not getattr(part, "thought", False)):
                                if timings["ttft_ms"] is None:
                                    timings["ttft_ms"] = round((clock() - t_start) * 1000, 1)
                                buf.add_text(part.text, getattr(part, "thought_signature", None))
                                yield {"type": "token", "text": part.text}
                    break
                except Exception as e:
                    if got_chunk or attempt == MODEL_RETRIES - 1 or not _is_retryable(e):
                        raise
                    yield {"type": "status",
                           "message": ("Model sibuk, mencoba lagi "
                                       f"({attempt + 1}/{MODEL_RETRIES - 1})...")}
                    await asyncio.sleep(RETRY_BASE_DELAY * (attempt + 1))
            timings["model_ms"] += (clock() - t_model) * 1000

            text = buf.text
            if not buf.calls:  # jawaban akhir
                answer = text
                trace.append({"step": step, "thought": "(final)", "action": None, "args": None,
                              "observation": None})
                break

            if text:  # teks yang sempat mengalir ternyata Thought, bukan jawaban
                yield {"type": "thought", "step": step, "text": text}
            contents.append(buf.content())

            responses = []
            for fc in buf.calls:
                args = dict(fc.args or {})
                yield {"type": "tool_start", "step": step, "tool": fc.name, "args": args}
                t_tool = clock()
                try:
                    obs = await tools.call(fc.name, args)
                except Exception as e:  # noqa: BLE001
                    obs = {"ok": False, "error_code": "INTERNAL_ERROR",
                           "message": f"Alat gagal: {type(e).__name__}",
                           "hint": "Coba ulang sekali; jika tetap gagal, sampaikan ke petugas."}
                ms = round((clock() - t_tool) * 1000, 1)
                timings["tool_ms"] += ms
                ok = bool(obs.get("ok"))
                if not ok:
                    tool_errors[fc.name] = tool_errors.get(fc.name, 0) + 1
                    if tool_errors[fc.name] > agent_core.MAX_TOOL_RETRY:
                        obs["hint"] = ("BATAS PERCOBAAN TERCAPAI. Berhenti memanggil tool ini; "
                                       "minta klarifikasi.")
                trace.append({"step": step, "thought": text, "action": fc.name, "args": args,
                              "observation": obs, "ms": ms})
                yield {"type": "tool_end", "step": step, "tool": fc.name, "args": args,
                       "ok": ok, "ms": ms, "observation": obs}
                responses.append(types.Part.from_function_response(
                    name=fc.name, response={"result": obs}))
            contents.append(types.Content(role="user", parts=responses))

        if answer is None:
            answer = ("Batas iterasi tercapai tanpa jawaban pasti. "
                      "Mohon konsultasikan dengan tenaga medis.")
        elif not answer:
            answer = MSG_EMPTY
        used_search = any(t["action"] == "search_sop_knowledge" for t in trace)
        if used_search and agent_core.DISCLAIMER not in answer:
            tail = f"\n\n{agent_core.DISCLAIMER}"
            answer += tail
            yield {"type": "token", "text": tail}
        yield finish(answer, q=q, flags=guard.flags)

    except (asyncio.CancelledError, GeneratorExit):
        raise
    except Exception as e:  # noqa: BLE001
        msg = _friendly_error(e)
        yield {"type": "error", "message": msg}
        yield finish(msg, q=q, error=f"{type(e).__name__}: {e}"[:200], flags=guard.flags)
