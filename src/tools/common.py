"""Kontrak respons seragam + helper validasi (disepakati bertiga)."""
import functools
from typing import Any

from pydantic import BaseModel, ValidationError

ERROR_CODES = {"INVALID_ARGUMENT", "CATEGORY_NOT_CONFIRMED", "NOT_FOUND", "INTERNAL_ERROR"}


def ok(data: dict, sources: list[str] | None = None) -> dict:
    return {"ok": True, "data": data, "sources": sources or []}


def err(code: str, message: str, hint: str = "") -> dict:
    assert code in ERROR_CODES
    return {"ok": False, "error_code": code, "message": message, "hint": hint}


def validate(model: type[BaseModel], **kwargs: Any) -> tuple[BaseModel | None, dict | None]:
    """Validasi argumen; kembalikan (objek, None) atau (None, error terstruktur)."""
    try:
        return model(**kwargs), None
    except ValidationError as e:
        first = e.errors()[0]
        field = ".".join(str(x) for x in first["loc"])
        return None, err("INVALID_ARGUMENT", f"Argumen '{field}' tidak valid: {first['msg']}",
                         "Periksa nilai yang diizinkan pada deskripsi tool, lalu coba lagi.")


def safe(fn):
    """Tool tidak boleh crash: exception apa pun jadi INTERNAL_ERROR."""
    @functools.wraps(fn)
    def wrapper(*a, **kw):
        try:
            return fn(*a, **kw)
        except Exception as e:  # noqa: BLE001
            return err("INTERNAL_ERROR", f"Kesalahan internal: {type(e).__name__}",
                       "Coba ulang sekali; jika tetap gagal, sampaikan ke petugas.")
    return wrapper
