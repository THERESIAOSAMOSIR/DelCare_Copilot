from typing import Literal

from pydantic import BaseModel, field_validator

from .common import err, ok, safe, validate
from .db import connect_ro


class StaffArgs(BaseModel):
    day: Literal["Senin", "Selasa", "Rabu", "Kamis", "Jumat"]
    shift: Literal["Pagi", "Sore"]

    @field_validator("day", "shift", mode="before")
    @classmethod
    def _norm(cls, v):
        return v.strip().capitalize() if isinstance(v, str) else v


@safe
def run(day, shift) -> dict:
    args, e = validate(StaffArgs, day=day, shift=shift)
    if e:
        return e
    with connect_ro() as c:
        row = c.execute("SELECT * FROM duty_roster WHERE day=? AND shift=?",
                        (args.day, args.shift)).fetchone()
    if not row:
        return err("NOT_FOUND", f"Jadwal {args.day} {args.shift} tidak ada.")
    return ok({"day": args.day, "shift": args.shift, "doctor": row["doctor"],
               "nurses": [row["nurse1"], row["nurse2"]]})
