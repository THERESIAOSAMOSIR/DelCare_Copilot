"""Tes logika ReAct agen dengan model palsu (tanpa kuota Gemini)."""
import asyncio
from types import SimpleNamespace

import pytest

from src import agent_core


def resp(text="", calls=()):
    parts = [SimpleNamespace(text=text, function_call=None)] if text else []
    parts += [SimpleNamespace(text=None, function_call=SimpleNamespace(name=n, args=a))
              for n, a in calls]
    return SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=parts))])


class FakeClient:
    def __init__(self, make_response):
        self.make_response = make_response
        self.n = 0
        self.models = self

    def generate_content(self, model, contents, config):
        self.n += 1
        return self.make_response(self.n)


class FakeTools:
    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    async def call(self, name, args):
        self.calls.append((name, args))
        return self.handler(name, args)


OK_SOP = {"ok": True, "sources": ["SOP-MED-007"], "data": {"status": "ACCEPTED"}}
ERR = {"ok": False, "error_code": "INVALID_ARGUMENT", "message": "x", "hint": "coba lagi"}


def run(monkeypatch, make_response, handler, question="tes"):
    monkeypatch.setenv("GEMINI_API_KEY", "kunci-palsu")
    monkeypatch.setattr(agent_core.genai, "Client", lambda api_key: FakeClient(make_response))
    tools = FakeTools(handler)
    result = asyncio.run(agent_core.run_agent(question, tools))
    return result, tools


def test_loop_berhenti_di_batas_iterasi(monkeypatch):
    result, tools = run(monkeypatch,
                        lambda i: resp("alasan", [("search_sop_knowledge", {"query": "asma"})]),
                        lambda n, a: OK_SOP)
    assert len(tools.calls) == agent_core.MAX_ITER
    assert "Batas iterasi" in result["final_answer"]


def test_hint_batas_percobaan_muncul_pada_kegagalan_ketiga(monkeypatch):
    def model(i):
        if i <= 3:
            return resp("coba", [("get_referral_route", {"triage_category": "BIRU"})])
        return resp("Mohon klarifikasi kategori.")
    result, _ = run(monkeypatch, model, lambda n, a: dict(ERR))
    hints = [t["observation"]["hint"] for t in result["trace"] if t["action"]]
    assert hints[0] == "coba lagi"
    assert "BATAS PERCOBAAN TERCAPAI" in hints[2]


def test_disclaimer_ditambahkan_saat_sop_dipakai(monkeypatch):
    def model(i):
        if i == 1:
            return resp("cari SOP", [("search_sop_knowledge", {"query": "asma"})])
        return resp("Tatalaksana asma [SOP-MED-007].")
    result, _ = run(monkeypatch, model, lambda n, a: OK_SOP)
    assert result["final_answer"].count(agent_core.DISCLAIMER) == 1


def test_disclaimer_tidak_digandakan(monkeypatch):
    def model(i):
        if i == 1:
            return resp("cari", [("search_sop_knowledge", {"query": "asma"})])
        return resp(f"Jawaban [SOP-MED-007]. {agent_core.DISCLAIMER}")
    result, _ = run(monkeypatch, model, lambda n, a: OK_SOP)
    assert result["final_answer"].count(agent_core.DISCLAIMER) == 1


def test_jawaban_langsung_tanpa_alat(monkeypatch):
    result, tools = run(monkeypatch, lambda i: resp("Halo, ada yang bisa dibantu?"),
                        lambda n, a: OK_SOP)
    assert tools.calls == []
    assert agent_core.DISCLAIMER not in result["final_answer"]
    assert result["trace"][0]["thought"] == "(final)"


def test_trace_mencatat_thought_action_observation(monkeypatch):
    def model(i):
        if i == 1:
            return resp("perlu SOP", [("search_sop_knowledge", {"query": "asma"})])
        return resp("selesai")
    result, _ = run(monkeypatch, model, lambda n, a: OK_SOP)
    langkah = result["trace"][0]
    assert langkah["thought"] == "perlu SOP"
    assert langkah["action"] == "search_sop_knowledge"
    assert langkah["args"] == {"query": "asma"}
    assert langkah["observation"]["ok"] is True


def test_generate_mengulang_saat_kuota_habis(monkeypatch):
    monkeypatch.setattr(agent_core.time, "sleep", lambda s: None)
    state = {"n": 0}

    def flaky(**kwargs):
        state["n"] += 1
        if state["n"] < 3:
            raise RuntimeError("429")
        return "ok"

    klien = SimpleNamespace(models=SimpleNamespace(generate_content=flaky))
    assert agent_core._generate(klien, [], None) == "ok"
    assert state["n"] == 3


def test_system_prompt_memuat_larangan_dan_penolakan():
    prompt = agent_core.SYSTEM_PROMPT
    assert "DILARANG" in prompt
    assert "REJECTED_OOD" in prompt
    assert "get_referral_route" in prompt


def test_deklarasi_alat_sama_dengan_server():
    nama = {d.name if hasattr(d, "name") else d["name"] for d in agent_core.TOOL_DECLS}
    assert nama == {"search_sop_knowledge", "get_referral_route",
                    "get_staff_on_duty", "check_hospital_availability"}