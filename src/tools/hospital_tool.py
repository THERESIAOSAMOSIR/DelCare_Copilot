from typing import Literal

from pydantic import BaseModel, field_validator

from .common import err, ok, safe, validate
from .db import connect_ro


class HospitalArgs(BaseModel):
    hospital: Literal["RS_A", "RS_B", "RS_C"]

    @field_validator("hospital", mode="before")
    @classmethod
    def _norm(cls, v):
        return v.strip().upper().replace(" ", "_") if isinstance(v, str) else v


@safe
def run(hospital) -> dict:
    args, e = validate(HospitalArgs, hospital=hospital)
    if e:
        return e
    with connect_ro() as c:
        row = c.execute("SELECT * FROM hospitals WHERE name=?", (args.hospital,)).fetchone()
    if not row:
        return err("NOT_FOUND", f"{args.hospital} tidak ditemukan.")
    return ok({"hospital": row["name"], "status": row["status"],
               "capacity": row["capacity"], "updated_at": row["updated_at"]})
