"""THERESIA: server FastMCP. Parameter sengaja longgar (str/int) agar validasi ketat
dilakukan Pydantic di dalam tool dan galat kembali sebagai JSON terstruktur (bukan protocol error).
Jalankan manual: uv run python src/mcp_server.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastmcp import FastMCP  # noqa: E402

from src.tools import hospital_tool, knowledge_tool, referral_tool, staff_tool  # noqa: E402

mcp = FastMCP("DelCare Tools")


@mcp.tool
def search_sop_knowledge(query: str, top_k: int | str = 3) -> dict:
    """Cari isi SOP klinik IT Del (RAG). Wajib dipakai untuk klaim klinis/prosedur.
    query: 3-300 karakter. top_k: 1-5. Hasil status ACCEPTED atau REJECTED_OOD."""
    return knowledge_tool.run(query, top_k)


@mcp.tool
def get_referral_route(triage_category: str, confirmed_by_medical_staff: bool | str) -> dict:
    """Rute & RS rujukan optimal (A*). triage_category: HIJAU/KUNING/MERAH, HARUS sudah
    ditetapkan tenaga medis. Set confirmed_by_medical_staff=true hanya jika petugas
    menyatakannya; jangan menebak."""
    if isinstance(confirmed_by_medical_staff, str):
        confirmed_by_medical_staff = confirmed_by_medical_staff.strip().lower() == "true"
    return referral_tool.run(triage_category, confirmed_by_medical_staff)


@mcp.tool
def get_staff_on_duty(day: str, shift: str) -> dict:
    """Dokter & perawat bertugas. day: Senin-Jumat. shift: Pagi atau Sore."""
    return staff_tool.run(day, shift)


@mcp.tool
def check_hospital_availability(hospital: str) -> dict:
    """Status kapasitas RS mitra. hospital: RS_A, RS_B, atau RS_C."""
    return hospital_tool.run(hospital)


if __name__ == "__main__":
    mcp.run()
