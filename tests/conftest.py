"""Fixture bersama: tes tidak boleh menulis ke logs/agent_log.jsonl milik pengguna."""
import pytest

from src import observability


@pytest.fixture(autouse=True)
def _log_ke_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(observability, "LOG_PATH", tmp_path / "agent_log.jsonl")
