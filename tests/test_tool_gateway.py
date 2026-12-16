"""Tes ToolGateway dengan klien MCP palsu (tanpa subprocess)."""
import asyncio
import json
from types import SimpleNamespace

import pytest

from src.tool_gateway import ToolGateway


def result(payload):
    return SimpleNamespace(content=[SimpleNamespace(text=json.dumps(payload))])


class FakeClient:
    instances = 0

    def __init__(self, behaviour=None):
        FakeClient.instances += 1
        self.behaviour = behaviour or (lambda n, a: result({"ok": True, "data": {"n": n}}))
        self.entered = self.exited = 0
        self.active = self.max_active = 0

    async def __aenter__(self):
        self.entered += 1
        return self

    async def __aexit__(self, *a):
        self.exited += 1

    async def list_tools(self):
        return [SimpleNamespace(name="search_sop_knowledge"),
                SimpleNamespace(name="get_staff_on_duty")]

    async def call_tool(self, name, args, raise_on_error=False):
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        try:
            await asyncio.sleep(0.01)
            out = self.behaviour(name, args)
            if isinstance(out, Exception):
                raise out
            return out
        finally:
            self.active -= 1


def run(coro):
    return asyncio.run(coro)


def test_koneksi_dibuka_sekali_dan_dipakai_ulang():
    FakeClient.instances = 0
    gw = ToolGateway(client_factory=FakeClient)

    async def go():
        a = await gw.call("get_staff_on_duty", {"day": "Senin", "shift": "Pagi"})
        b = await gw.call("get_staff_on_duty", {"day": "Selasa", "shift": "Pagi"})
        await gw.close()
        return a, b

    a, b = run(go())
    assert a["ok"] and b["ok"] and FakeClient.instances == 1


def test_health_melaporkan_daftar_alat():
    gw = ToolGateway(client_factory=FakeClient)
    h = run(gw.health())
    assert h["connected"] and h["tools"] == ["search_sop_knowledge", "get_staff_on_duty"]


def test_health_gagal_tidak_melempar():
    def boom():
        raise OSError("server mati")
    h = run(ToolGateway(client_factory=boom).health())
    assert not h["connected"] and "server mati" in h["error"]


def test_panggilan_bersamaan_diserialkan():
    created = []

    def factory():
        c = FakeClient()
        created.append(c)
        return c

    gw = ToolGateway(client_factory=factory)

    async def go():
        await asyncio.gather(*[gw.call("get_staff_on_duty", {}) for _ in range(5)])

    run(go())
    assert created[0].max_active == 1


def test_galat_transport_mengulang_sekali_lalu_berhasil():
    state = {"n": 0}

    def behaviour(n, a):
        state["n"] += 1
        return RuntimeError("pipa putus") if state["n"] == 1 else result({"ok": True, "data": {}})

    gw = ToolGateway(client_factory=lambda: FakeClient(behaviour))
    assert run(gw.call("x", {}))["ok"] is True
    assert state["n"] == 2


def test_galat_terus_menerus_jadi_kontrak_galat_bukan_exception():
    gw = ToolGateway(client_factory=lambda: FakeClient(lambda n, a: RuntimeError("mati")))
    out = run(gw.call("x", {}))
    assert out["ok"] is False and out["error_code"] == "INTERNAL_ERROR" and out["hint"]


def test_timeout_menghasilkan_galat_terstruktur():
    class Slow(FakeClient):
        async def call_tool(self, *a, **k):
            await asyncio.sleep(1)

    gw = ToolGateway(client_factory=Slow, call_timeout=0.05)
    out = run(gw.call("x", {}))
    assert out["ok"] is False and "tidak merespons" in out["message"]


def test_respons_tidak_terbaca_jadi_internal_error():
    gw = ToolGateway(client_factory=lambda: FakeClient(
        lambda n, a: SimpleNamespace(content=[SimpleNamespace(text="bukan json")])))
    out = run(gw.call("x", {}))
    assert out["ok"] is False and out["error_code"] == "INTERNAL_ERROR"


def test_pembatalan_mereset_koneksi_dan_diteruskan():
    class Hang(FakeClient):
        async def call_tool(self, *a, **k):
            await asyncio.sleep(10)

    gw = ToolGateway(client_factory=Hang)

    async def go():
        task = asyncio.create_task(gw.call("x", {}))
        await asyncio.sleep(0.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        return gw.connected

    assert run(go()) is False
