# Starter Kit M4 - DelCare Copilot
1. Salin folder src/, scripts/, tests/ ke repo (JANGAN menimpa file M1-M3). Salin .env.example -> .env.
2. `uv add google-genai fastmcp pydantic python-dotenv`
3. `uv run python scripts/init_business_db.py`
4. `uv run pytest tests/test_mcp_tools.py -v`
5. Agen mock: `uv run python -m src.agent_core --mock "tes"` | asli: tanpa --mock | skenario: `--scenarios`

TODO per anggota (cari "TODO"):
- Angga : knowledge_tool._search (hubungkan retriever M3), kalibrasi OOD_THRESHOLD
- Theresia: referral_tool._run_astar (hubungkan A* M1)
- Enjel : uji agen, sesuaikan SYSTEM_PROMPT
