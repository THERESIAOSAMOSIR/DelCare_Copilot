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

def test_referral_merah_picks_rs_a():
    r = referral_tool.run("merah", True)  # normalisasi huruf
    assert r["ok"] and r["data"]["hospital"] == "RS_A"
    assert r["data"]["total_cost"] == 10


def test_referral_kuning_picks_rs_a():
    r = referral_tool.run("KUNING", True)
    assert r["ok"] and r["data"]["hospital"] == "RS_A"


def test_referral_hijau_has_no_referral_path():
    r = referral_tool.run("HIJAU", True)
    assert not r["ok"] and r["error_code"] == "NOT_FOUND"


def test_referral_string_flag_is_rejected_safely():
    r = referral_tool.run("MERAH", "mungkin")
    assert not r["ok"] and r["error_code"] == "INVALID_ARGUMENT"


def test_error_responses_always_have_hint():
    r = hospital_tool.run("RS_Z")
    assert set(r) == {"ok", "error_code", "message", "hint"} and r["hint"]