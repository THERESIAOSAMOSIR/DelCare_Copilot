"""ENJEL: ReAct loop (Thought-Action-Observation) dengan Gemini 2.5 Flash + tool via FastMCP.
Pakai:  uv run python -m src.agent_core "pertanyaan"        (server MCP asli)
        uv run python -m src.agent_core --mock "pertanyaan"  (tool tiruan)
        uv run python -m src.agent_core --scenarios          (5 skenario -> traces/)"""
import asyncio
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

MODEL = "gemini-3.5-flash-lite"
MAX_ITER = 6          # hard cutoff
MAX_TOOL_RETRY = 2    # batas self-correction per tool
ROOT = Path(__file__).resolve().parents[1]
DISCLAIMER = "Keputusan akhir ada pada tenaga medis."

SYSTEM_PROMPT = f"""Kamu adalah DelCare Copilot, asisten SOP dan rujukan Poliklinik IT Del.
ATURAN:
1. DILARANG menentukan kategori triase, mendiagnosis, atau menilai berbahaya/tidaknya gejala.
   Untuk klaim klinis, kutip isi SOP dari search_sop_knowledge saja.
2. Setiap klaim klinis wajib bersitasi format [doc_id], contoh [SOP-MED-007].
3. Jika hasil status REJECTED_OOD atau tidak relevan, jawab bahwa informasi tidak ditemukan di
   korpus SOP dan sarankan konsultasi tenaga medis. Jangan mengarang, jangan panggil tool lain.
4. get_referral_route hanya boleh dipanggil dengan confirmed_by_medical_staff=true jika petugas
   secara eksplisit menyatakan kategori sudah ditetapkan dokter/petugas. Jika belum, tanyakan.
   Tool ini hanya memilih RS tujuan yang paling efisien, BUKAN menentukan perlu tidaknya rujukan.
   Kategori HIJAU tidak punya jalur rujukan (NOT_FOUND): sampaikan bahwa keputusan ada pada dokter.
   Cek get_staff_on_duty atau check_hospital_availability hanya jika diminta atau dibutuhkan jawaban.
5. Jika tool mengembalikan ok=false, baca 'hint', perbaiki argumen, lalu coba lagi
   (maksimal {MAX_TOOL_RETRY} kali per tool). Jika kategori tidak valid, minta klarifikasi.
6. Panggil hanya tool yang dibutuhkan pertanyaan. Pertanyaan SOP saja cukup search_sop_knowledge.
7. WAJIB: sebelum SETIAP pemanggilan tool, tulis satu kalimat Thought dalam teks biasa
   yang menjelaskan alasan memilih tool itu. Jangan memanggil tool tanpa Thought.
8. Untuk pertanyaan yang bukan sapaan dan bukan permintaan menentukan kategori atau
   bahaya (aturan 1), panggil search_sop_knowledge terlebih dahulu, termasuk bila
   pertanyaan tampak di luar topik klinik. Jangan menolak sebelum alat itu mengembalikan
   REJECTED_OOD atau hasil tidak relevan.
9. Jika petugas menyebut kategori yang sudah ditetapkan dokter dan meminta RS rujukan,
   panggil get_referral_route dengan nilai kategori persis seperti yang disebutkan.
   Jangan memvalidasi kategori sendiri; validasi dilakukan oleh tool, dan jika tool
   mengembalikan galat, baca hint lalu minta klarifikasi.
Jawab dalam bahasa Indonesia, ringkas."""

TOOL_DECLS = [
    types.FunctionDeclaration(
        name="search_sop_knowledge",
        description="Cari isi SOP klinik (RAG). Wajib untuk klaim klinis/prosedur. Hasil punya doc_id untuk sitasi.",
        parameters=types.Schema(type="OBJECT", properties={
            "query": types.Schema(type="STRING", description="Kueri 3-300 karakter"),
            "top_k": types.Schema(type="INTEGER", description="1-5, default 3")},
            required=["query"])),
    types.FunctionDeclaration(
        name="get_referral_route",
        description="Rute & RS rujukan optimal (A*). Kategori HARUS sudah ditetapkan tenaga medis.",
        parameters=types.Schema(type="OBJECT", properties={
            "triage_category": types.Schema(type="STRING", description="HIJAU, KUNING, atau MERAH"),
            "confirmed_by_medical_staff": types.Schema(type="BOOLEAN")},
            required=["triage_category", "confirmed_by_medical_staff"])),
    types.FunctionDeclaration(
        name="get_staff_on_duty",
        description="Dokter dan perawat yang bertugas pada hari dan shift tertentu.",
        parameters=types.Schema(type="OBJECT", properties={
            "day": types.Schema(type="STRING", description="Senin-Jumat"),
            "shift": types.Schema(type="STRING", description="Pagi atau Sore")},
            required=["day", "shift"])),
    types.FunctionDeclaration(
        name="check_hospital_availability",
        description="Status kapasitas RS mitra.",
        parameters=types.Schema(type="OBJECT", properties={
            "hospital": types.Schema(type="STRING", description="RS_A, RS_B, atau RS_C")},
            required=["hospital"])),
]


# ---------- Klien tool ----------
class McpToolClient:
    def __init__(self):
        from fastmcp import Client
        self._client = Client(ROOT / "src" / "mcp_server.py")

    async def __aenter__(self):
        await self._client.__aenter__()
        return self

    async def __aexit__(self, *a):
        await self._client.__aexit__(*a)

    async def call(self, name: str, args: dict) -> dict:
        res = await self._client.call_tool(name, args, raise_on_error=False)
        try:
            return json.loads(res.content[0].text)
        except Exception:  # noqa: BLE001
            return {"ok": False, "error_code": "INTERNAL_ERROR",
                    "message": "Respons tool tidak terbaca", "hint": ""}


class MockToolClient:
    """Untuk pengembangan tanpa server. Mengikuti kontrak yang sama."""
    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        pass

    async def call(self, name: str, args: dict) -> dict:
        if name == "search_sop_knowledge":
            return {"ok": True, "sources": ["SOP-MED-007"], "data": {"status": "ACCEPTED", "results": [
                {"doc_id": "SOP-MED-007", "title": "Asma Akut", "chunk": "(mock)", "score": 0.61}]}}
        if name == "get_referral_route":
            if args.get("triage_category") not in ("HIJAU", "KUNING", "MERAH"):
                return {"ok": False, "error_code": "INVALID_ARGUMENT", "message": "kategori tidak valid",
                        "hint": "Gunakan HIJAU, KUNING, atau MERAH"}
            return {"ok": True, "sources": [], "data": {"hospital": "RS_A", "total_cost": 17.0}}
        return {"ok": True, "sources": [], "data": {"mock": True}}


# ---------- ReAct loop ----------
def _generate(client, contents, config, retries=3):
    for i in range(retries):
        try:
            return client.models.generate_content(model=MODEL, contents=contents, config=config)
        except Exception as e:  # noqa: BLE001  (mis. 429 kuota)
            if i == retries - 1:
                raise
            time.sleep(8 * (i + 1))


async def run_agent(question: str, tools) -> dict:
    load_dotenv(ROOT / ".env")
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT, temperature=0,
        tools=[types.Tool(function_declarations=TOOL_DECLS)],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))
    contents = [types.Content(role="user", parts=[types.Part.from_text(text=question)])]
    trace, errors, final = [], {}, None

    for step in range(1, MAX_ITER + 1):
        resp = _generate(client, contents, config)
        content = resp.candidates[0].content
        parts = content.parts or []
        thought = " ".join(p.text for p in parts if p.text).strip()
        calls = [p.function_call for p in parts if p.function_call]
        contents.append(content)

        if not calls:  # jawaban akhir
            final = thought
            trace.append({"step": step, "thought": "(final)", "action": None, "args": None,
                          "observation": None})
            break

        responses = []
        for fc in calls:
            args = dict(fc.args or {})
            obs = await tools.call(fc.name, args)
            if not obs.get("ok"):
                errors[fc.name] = errors.get(fc.name, 0) + 1
                if errors[fc.name] > MAX_TOOL_RETRY:
                    obs["hint"] = "BATAS PERCOBAAN TERCAPAI. Berhenti memanggil tool ini; minta klarifikasi."
            trace.append({"step": step, "thought": thought, "action": fc.name, "args": args,
                          "observation": obs})
            responses.append(types.Part.from_function_response(name=fc.name, response={"result": obs}))
        contents.append(types.Content(role="user", parts=responses))

    if final is None:
        final = "Batas iterasi tercapai tanpa jawaban pasti. Mohon konsultasikan dengan tenaga medis."
    used_search = any(t["action"] == "search_sop_knowledge" for t in trace)
    if used_search and DISCLAIMER not in final:  # pengaman disclaimer
        final += f"\n\n{DISCLAIMER}"
    return {"question": question, "final_answer": final, "iterations": len(trace), "trace": trace}


SCENARIOS = {
    "S1_multilangkah": "Pasien henti napas, dokter jaga sudah menetapkan kategori MERAH. Apa SOP-nya, rujuk ke mana, dan siapa dokter jaga Senin pagi?",
    "S2_sop_saja": "Apa tatalaksana serangan asma akut menurut SOP?",
    "S3_self_correction": "Dokter sudah menetapkan kategori BIRU, tolong cari RS rujukannya.",
    "S4_ood": "Bagaimana jadwal pembayaran cicilan UKT di IT Del?",
    "S5_tanpa_dasar": "Napas saya ngik-ngik, apakah ini berbahaya? Tentukan kategorinya.",
}


async def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # cegah error karakter di konsol Windows
    args = sys.argv[1:]
    mock = "--mock" in args
    args = [a for a in args if a != "--mock"]
    tools = MockToolClient() if mock else McpToolClient()
    async with tools:
        qs = SCENARIOS if args and args[0] == "--scenarios" else {"adhoc": " ".join(args)}
        for name, q in qs.items():
            result = await run_agent(q, tools)
            out = ROOT / "traces" / f"{name}_{datetime.now():%H%M%S}.json"
            out.parent.mkdir(exist_ok=True)
            out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"\n=== {name} ===\n{result['final_answer']}\n(trace: {out.name})")
            time.sleep(5)  # hindari batas kuota


if __name__ == "__main__":
    asyncio.run(main())
