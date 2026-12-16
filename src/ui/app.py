"""THERESIA: perakitan aplikasi dan peluncur dashboard DelCare Copilot (M5).

Jalankan dari akar repo:
    uv run python app.py                 # agen asli (Gemini + server MCP)
    uv run python app.py --demo          # putar ulang rekaman trace M4 (tanpa API key)
    uv run python app.py --port 7861 --share
"""
from __future__ import annotations

import argparse
import os
import sys

from dotenv import load_dotenv

from src import agent_core, agent_stream
from src.tool_gateway import ToolGateway
from src.ui import layout
from src.ui.replay import ReplayBackend

DEFAULT_PORT = 7860


def _key_present() -> bool:
    load_dotenv(agent_core.ROOT / ".env")
    return bool(os.environ.get("GEMINI_API_KEY"))


def create_app(demo_mode: bool = False):
    """Kembalikan (demo, launch_kwargs). Tidak membuka koneksi apa pun sampai halaman dimuat."""
    if demo_mode:
        backend = ReplayBackend()
        return layout.build_demo(
            stream_factory=backend.stream, health_fn=backend.health,
            examples=(backend.example_questions + [layout.EXAMPLES[-1]]) or None)

    gateway = ToolGateway()
    state = {"warmed": False}

    def stream_factory(question, history, session_id, staff_category):
        return agent_stream.run_agent_stream(
            question, gateway, history, session_id=session_id, staff_category=staff_category)

    async def warmup() -> None:
        """Panaskan server MCP dan model embedding sekali agar pertanyaan pertama tidak lambat."""
        if state["warmed"]:
            return
        state["warmed"] = True
        await gateway.call("search_sop_knowledge", {"query": "triase prioritas klinik", "top_k": 1})

    def note() -> str:
        return "" if _key_present() else agent_stream.MSG_NO_KEY

    return layout.build_demo(
        stream_factory=stream_factory, health_fn=gateway.health, warmup_fn=warmup,
        note_fn=note)


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # cegah error karakter di konsol Windows
    p = argparse.ArgumentParser(description="Dashboard Gradio DelCare Copilot")
    p.add_argument("--demo", action="store_true", help="putar ulang rekaman trace M4 (offline)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.add_argument("--share", action="store_true", help="buat tautan publik sementara Gradio")
    args = p.parse_args(argv)

    demo, launch_kw = create_app(demo_mode=args.demo)
    if not args.demo and not _key_present():
        print("PERINGATAN: GEMINI_API_KEY belum diatur (.env). Gunakan --demo untuk mode offline.")
    demo.launch(server_name=args.host, server_port=args.port, share=args.share, **launch_kw)


if __name__ == "__main__":
    main()
