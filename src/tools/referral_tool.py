"""THERESIA: rute rujukan via A* (M1). Menolak jika kategori belum dikonfirmasi tenaga medis.
A* dimulai dari node keputusan rujuk, jadi tool hanya memilih RS tujuan,
bukan menentukan apakah pasien perlu dirujuk (itu keputusan dokter)."""
from typing import Literal

from pydantic import BaseModel, field_validator

from .common import err, ok, safe, validate

START = {"KUNING": "KEPUTUSAN_RUJUK_KUNING", "MERAH": "KEPUTUSAN_RUJUK_MERAH"}
HOSPITAL_BY_GOAL = {"SELESAI_RUJUK_A": "RS_A", "SELESAI_RUJUK_B": "RS_B", "SELESAI_RUJUK_C": "RS_C"}


class ReferralArgs(BaseModel):
    triage_category: Literal["HIJAU", "KUNING", "MERAH"]
    confirmed_by_medical_staff: bool

    @field_validator("triage_category", mode="before")
    @classmethod
    def _norm(cls, v):
        return v.strip().upper() if isinstance(v, str) else v


def _run_astar(start: str):
    """Panggil A* M1. Mengembalikan SearchResult (path bisa None jika tidak ada jalur)."""
    from src.search.astar import astar_search
    return astar_search(start)


@safe
def run(triage_category, confirmed_by_medical_staff) -> dict:
    args, e = validate(ReferralArgs, triage_category=triage_category,
                       confirmed_by_medical_staff=confirmed_by_medical_staff)
    if e:
        return e
    if not args.confirmed_by_medical_staff:
        return err("CATEGORY_NOT_CONFIRMED",
                   "Kategori triase belum dikonfirmasi tenaga medis.",
                   "Minta dokter/petugas menetapkan kategori; agen tidak boleh menentukannya.")
    if args.triage_category not in START:
        return err("NOT_FOUND",
                   "Kategori HIJAU tidak memiliki jalur rujukan pada graf layanan.",
                   "Kategori HIJAU ditangani rawat jalan mandiri; keputusan akhir ada pada dokter.")
    res = _run_astar(START[args.triage_category])
    if not res.path:
        return err("NOT_FOUND", f"Tidak ada jalur rujukan untuk kategori {args.triage_category}.")
    goal = res.path[-1]
    return ok({"category": args.triage_category,
               "hospital": HOSPITAL_BY_GOAL.get(goal),
               "outcome": goal,
               "path": list(res.path),
               "actions": list(res.actions),
               "total_cost": res.total_cost})