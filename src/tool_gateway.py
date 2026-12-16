"""ENJEL: koneksi MCP bersama (satu proses server untuk seluruh aplikasi), aman untuk Gradio.

Masalah yang dipecahkan:
- Membuka server MCP baru tiap pertanyaan memuat ulang model embedding (lambat, beberapa detik).
  Di sini koneksi dibuka SEKALI (lazy) lalu dipakai ulang.
- Beberapa sesi Gradio bisa memanggil alat bersamaan; satu asyncio.Lock menserialkan panggilan
  ke transport stdio agar tidak saling menimpa.
- Server yang macet tidak boleh membekukan UI: setiap panggilan dibatasi timeout dan, jika
  gagal karena transport, koneksi direset dan dicoba sekali lagi.
- Semua galat kembali sebagai kontrak respons M4 {ok: false, error_code, message, hint}; metode
  call() tidak pernah melempar (kecuali pembatalan oleh pengguna).
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SERVER_PATH = ROOT / "src" / "mcp_server.py"
TOOL_NAMES = ("search_sop_knowledge", "get_referral_route", "get_staff_on_duty",
              "check_hospital_availability")
DEFAULT_TIMEOUT = 60.0   # detik; panggilan pertama ke search memuat model embedding


def _default_client_factory():
    from fastmcp import Client
    return Client(SERVER_PATH)


def _error(code: str, message: str, hint: str = "") -> dict:
    return {"ok": False, "error_code": code, "message": message, "hint": hint}


def _parse_result(res: Any) -> dict:
    """Ubah hasil call_tool FastMCP menjadi dict kontrak M4."""
    with contextlib.suppress(Exception):
        return json.loads(res.content[0].text)
    for attr in ("data", "structured_content"):
        val = getattr(res, attr, None)
        if isinstance(val, dict) and "ok" in val:
            return val
    return _error("INTERNAL_ERROR", "Respons tool tidak terbaca",
                  "Coba ulang sekali; jika tetap gagal, sampaikan ke petugas.")


class ToolGateway:
    def __init__(self, client_factory: Callable[[], Any] | None = None,
                 call_timeout: float = DEFAULT_TIMEOUT):
        self._factory = client_factory or _default_client_factory
        self._timeout = call_timeout
        self._client: Any = None
        self._lock: asyncio.Lock | None = None
        self.last_error: str | None = None
        self.tool_names: list[str] = []

    # Lock dibuat lazy supaya objek aman dibuat di luar event loop.
    def _get_lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    @property
    def connected(self) -> bool:
        return self._client is not None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        await self.close()

    async def _connect(self) -> None:
        client = self._factory()
        await asyncio.wait_for(client.__aenter__(), timeout=self._timeout)
        self._client = client
        try:
            tools = await asyncio.wait_for(client.list_tools(), timeout=self._timeout)
            self.tool_names = [t.name for t in tools]
        except Exception:  # noqa: BLE001
            self.tool_names = list(TOOL_NAMES)
        self.last_error = None

    async def close(self) -> None:
        client, self._client = self._client, None
        if client is not None:
            with contextlib.suppress(Exception):
                await asyncio.wait_for(client.__aexit__(None, None, None), timeout=10)

    async def _reset(self) -> None:
        await self.close()

    async def health(self) -> dict:
        """Cek koneksi (membuka bila perlu). Dipakai indikator status di UI."""
        async with self._get_lock():
            t0 = time.perf_counter()
            try:
                if not self.connected:
                    await self._connect()
                return {"connected": True, "tools": list(self.tool_names), "error": None,
                        "ms": round((time.perf_counter() - t0) * 1000)}
            except Exception as e:  # noqa: BLE001
                self.last_error = f"{type(e).__name__}: {e}"[:200]
                await self._reset()
                return {"connected": False, "tools": [], "error": self.last_error,
                        "ms": round((time.perf_counter() - t0) * 1000)}

    async def call(self, name: str, args: dict) -> dict:
        """Panggil alat MCP. Tidak melempar; galat dikembalikan sebagai kontrak M4."""
        async with self._get_lock():
            for attempt in (1, 2):
                try:
                    if not self.connected:
                        await self._connect()
                    res = await asyncio.wait_for(
                        self._client.call_tool(name, args, raise_on_error=False),
                        timeout=self._timeout)
                    return _parse_result(res)
                except asyncio.CancelledError:
                    await self._reset()  # status transport tidak pasti setelah dibatalkan
                    raise
                except TimeoutError:
                    await self._reset()
                    self.last_error = f"timeout {self._timeout:.0f}s pada {name}"
                    if attempt == 2:
                        return _error("INTERNAL_ERROR",
                                      f"Alat {name} tidak merespons dalam "
                                      f"{self._timeout:.0f} detik.",
                                      "Coba ulang sekali; jika tetap gagal, sampaikan ke petugas.")
                except Exception as e:  # noqa: BLE001
                    await self._reset()
                    self.last_error = f"{type(e).__name__}: {e}"[:200]
                    if attempt == 2:
                        return _error("INTERNAL_ERROR", "Server alat tidak dapat dihubungi.",
                                      "Coba ulang sekali; jika tetap gagal, sampaikan ke petugas.")
            return _error("INTERNAL_ERROR", "Gagal memanggil alat.")  # tak tercapai
