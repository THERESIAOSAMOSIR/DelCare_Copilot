"""ANGGA: log observabilitas terstruktur (lapis 5, M5).

Setiap giliran percakapan ditulis sebagai satu baris JSON ke logs/agent_log.jsonl.
Untuk menjaga privasi (UU PDP No. 27/2022) teks pertanyaan TIDAK disimpan: hanya panjang dan
hash pendek. Log tidak pernah boleh membuat aplikasi crash, jadi semua galat I/O ditelan.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG_PATH = Path(os.environ.get("DELCARE_LOG_PATH", ROOT / "logs" / "agent_log.jsonl"))
_lock = threading.Lock()


def short_hash(text: str, n: int = 8) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:n]


def build_record(*, session_id: str, question: str, answer: str, trace: list[dict],
                 timings: dict, blocked: bool = False, flags=(), error: str | None = None,
                 cited_ids=()) -> dict:
    tools = [{"name": t["action"], "ok": bool((t.get("observation") or {}).get("ok")),
              "ms": t.get("ms")} for t in trace or [] if t.get("action")]
    return {
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "session": short_hash(session_id),
        "q_len": len(question or ""),
        "q_hash": short_hash(question),
        "answer_len": len(answer or ""),
        "blocked": blocked,
        "flags": list(flags),
        "tools": tools,
        "iterations": len(trace or []),
        "cited": list(cited_ids),
        "timings": timings,
        "error": error,
    }


def log_turn(record: dict, path: Path | None = None) -> bool:
    """Tambahkan satu baris log. True jika berhasil, False jika gagal (tidak pernah melempar)."""
    target = Path(path) if path else LOG_PATH
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(record, ensure_ascii=False)
        with _lock, target.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
        return True
    except Exception:  # noqa: BLE001
        return False


def read_log(path: Path | None = None) -> list[dict]:
    target = Path(path) if path else LOG_PATH
    if not target.exists():
        return []
    rows = []
    for line in target.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows
