"""THERESIA: uji tool tanpa server (logika murni)."""
import pytest

from src.tools import hospital_tool, referral_tool, staff_tool


def test_referral_rejects_unconfirmed():
    r = referral_tool.run("MERAH", False)
    assert not r["ok"] and r["error_code"] == "CATEGORY_NOT_CONFIRMED"


def test_referral_invalid_category():
    r = referral_tool.run("BIRU", True)
    assert not r["ok"] and r["error_code"] == "INVALID_ARGUMENT" and r["hint"]


@pytest.mark.parametrize("day,shift", [("Minggu", "Pagi"), ("Senin", "Malam"), (None, 1)])
def test_staff_invalid_args_do_not_crash(day, shift):
    assert staff_tool.run(day, shift)["error_code"] == "INVALID_ARGUMENT"


def test_staff_ok():
    r = staff_tool.run("senin", "pagi")  # normalisasi huruf
    assert r["ok"] and r["data"]["doctor"] == "D1"


def test_hospital_ok_and_invalid():
    assert hospital_tool.run("rs_a")["ok"]
    assert hospital_tool.run("RS_Z")["error_code"] == "INVALID_ARGUMENT"
