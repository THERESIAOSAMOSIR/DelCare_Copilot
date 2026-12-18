"""THERESIA: pembuat HTML untuk panel kanan dashboard (M5). Murni: string masuk, string keluar.

Semua teks dari model/pengguna/alat DI-ESCAPE (html.escape) sebelum masuk ke HTML, sehingga isi
jawaban tidak dapat menyisipkan tag atau skrip ke halaman.
"""
from __future__ import annotations

import json
from html import escape

from src.session import STOP_ERROR

TOOL_META = {
    "search_sop_knowledge": ("🔎", "Cari SOP (RAG)"),
    "get_referral_route": ("🚑", "Rute rujukan (A*)"),
    "get_staff_on_duty": ("👩‍⚕️", "Jadwal jaga (CSP)"),
    "check_hospital_availability": ("🏥", "Kapasitas RS"),
}
ALL_TOOLS = tuple(TOOL_META)
STATE_LABEL = {"ok": "OK", "error": "GAGAL", "running": "BERJALAN", "idle": "SIAGA",
               "final": "JAWABAN"}
MAX_RAW = 1500
MAX_CHUNK = 420


def _e(x) -> str:
    return escape(str(x if x is not None else ""), quote=True)

def tool_label(name: str) -> str:
    icon, label = TOOL_META.get(name, ("🔧", name or "alat"))
    return f"{icon} {label}"

def fmt_ms(ms) -> str:
    if ms is None:
        return "–"
    ms = float(ms)
    return f"{ms:.0f} ms" if ms < 1000 else f"{ms / 1000:.1f} s"


def summarize_observation(tool: str, obs: dict | None) -> str:
    """Ringkasan satu baris yang mudah dibaca pengguna bisnis."""
    if not obs:
        return ""
    if not obs.get("ok"):
        return f"{obs.get('error_code', 'GALAT')}: {obs.get('message', '')}".strip(": ")
    d = obs.get("data") or {}
    if tool == "search_sop_knowledge":
        n = len(d.get("results") or [])
        if d.get("status") == "REJECTED_OOD":
            return f"REJECTED_OOD · skor tertinggi {d.get('best_score', 0):.2f} di bawah ambang"
        return f"ACCEPTED · skor tertinggi {d.get('best_score', 0):.2f} · {n} potongan"
    if tool == "get_referral_route":
        return f"{d.get('hospital', '?')} · total biaya {d.get('total_cost', '?')}"
    if tool == "get_staff_on_duty":
        nurses = ", ".join(d.get("nurses") or [])
        return f"dokter {d.get('doctor', '?')} · perawat {nurses or '?'}"
    if tool == "check_hospital_availability":
        return f"{d.get('status', '?')} · kapasitas {d.get('capacity', '?')}"
    return "berhasil"


def _raw(obs) -> str:
    try:
        text = json.dumps(obs, ensure_ascii=False, indent=2)
    except (TypeError, ValueError):
        text = str(obs)
    return text if len(text) <= MAX_RAW else text[:MAX_RAW] + "\n… (dipotong)"


# ------------------------------------------------------------------ Thought Trace
def view_from_turn(index: int, turn) -> dict:
    """Ubah Turn tersimpan menjadi 'view' yang dipakai render_trace."""
    steps = []
    for t in turn.trace:
        if t.get("action"):
            obs = t.get("observation") or {}
            steps.append({"step": t["step"], "tool": t["action"], "args": t.get("args") or {},
                          "thought": t.get("thought") or "",
                          "state": "ok" if obs.get("ok") else "error",
                          "ms": t.get("ms"), "obs": obs})
        else:
            steps.append({"step": t["step"], "tool": None, "state": "final"})
    if turn.blocked:
        steps = [{"step": 1, "tool": None, "state": "blocked"}]
    return {"index": index, "question": turn.question, "steps": steps, "timings": turn.timings,
            "done": True, "blocked": turn.blocked, "error": turn.error}


def _render_step(s: dict) -> str:
    state = s.get("state", "idle")
    if state == "blocked":
        return ('<li class="dc-step error"><div class="dc-step-head">🛡 Guardrail '
                '<span class="dc-badge error">DITOLAK</span></div>'
                '<div class="dc-obs">Input diblokir sebelum sampai ke model atau alat.</div></li>')
    if s.get("tool") is None:
        return ('<li class="dc-step final"><div class="dc-step-head">💬 Jawaban akhir '
                '<span class="dc-badge final">JAWABAN</span></div>'
                '<div class="dc-obs">Agen menyusun jawaban dari observasi di atas.</div></li>')
    parts = [(f'<li class="dc-step {_e(state)}"><div class="dc-step-head">'
              f'Langkah {_e(s.get("step"))}: {_e(tool_label(s["tool"]))} '
              f'<span class="dc-badge {_e(state)}">{STATE_LABEL.get(state, state)}</span>'
              f'<span class="dc-ms">{fmt_ms(s.get("ms"))}</span></div>')]
    if s.get("thought"):
        parts.append(f'<div class="dc-thought"><span class="dc-label">Thought:</span> '
                     f'{_e(s["thought"])}</div>')
    args = json.dumps(s.get("args") or {}, ensure_ascii=False)
    parts.append(f'<div class="dc-thought"><span class="dc-label">Action:</span> '
                 f'<code>{_e(s["tool"])}({_e(args)})</code></div>')
    if s.get("obs") is not None:
        parts.append(f'<div class="dc-obs"><span class="dc-label">Observation:</span> '
                     f'{_e(summarize_observation(s["tool"], s["obs"]))}</div>'
                     f'<details><summary>Observasi mentah (JSON)</summary>'
                     f'<pre>{_e(_raw(s["obs"]))}</pre></details>')
    elif state == "running":
        parts.append('<div class="dc-obs"><span class="dc-label">Observation:</span> '
                     'menunggu hasil alat…</div>')
    parts.append("</li>")
    return "".join(parts)


def render_trace(views: list[dict]) -> str:
    """Accordion <details><summary>Thought Trace</summary> per giliran; giliran terbaru terbuka."""
    if not views:
        return ('<div class="dc-panel dc-empty">Belum ada percakapan.<br>'
                'Jejak penalaran agen (Thought → Action → Observation) akan tampil di sini.</div>')
    out = ['<div class="dc-panel">']
    last = len(views) - 1
    for i, v in enumerate(views):
        t = v.get("timings") or {}
        meta = f'{len(v.get("steps", []))} langkah'
        if v.get("done") and t.get("total_ms") is not None:
            meta += f' · {fmt_ms(t["total_ms"])}'
        elif not v.get("done"):
            meta += " · berjalan…"
        open_attr = " open" if i == last else ""
        out.append(f'<details class="dc-turn"{open_attr}><summary>Thought Trace — giliran '
                   f'{_e(v.get("index"))} <span class="dc-meta">{meta}</span></summary>'
                   f'<div class="dc-q">“{_e(v.get("question", ""))}”</div><ol class="dc-steps">')
        out.extend(_render_step(s) for s in v.get("steps", []))
        if v.get("error") == STOP_ERROR:
            out.append('<li class="dc-step idle"><div class="dc-step-head">⏹ Dihentikan pengguna '
                       '<span class="dc-badge idle">DIHENTIKAN</span></div></li>')
        elif v.get("error"):
            out.append('<li class="dc-step error"><div class="dc-step-head">⚠ Galat layanan '
                       '<span class="dc-badge error">GAGAL</span></div></li>')
        out.append("</ol></details>")
    out.append("</div>")
    return "".join(out)


# ------------------------------------------------------------------ Sumber SOP
def render_sources(citations: list[dict], unverified: list[str] | None = None,
                   searching: bool = False) -> str:
    out = ['<div class="dc-panel">']
    if unverified:
        ids = ", ".join(_e(u) for u in unverified)
        out.append(f'<div class="dc-warn">Jawaban menyitir <b>{ids}</b> yang tidak ditemukan '
                   f'pada hasil pencarian giliran ini. Anggap belum terverifikasi dan periksa '
                   f'dokumen aslinya.</div>')
    if not citations:
        msg = ("🔎 Sedang mencari di basis pengetahuan SOP…" if searching else
               "Belum ada sumber. Dokumen SOP yang dipakai agen akan tampil di sini, lengkap "
               "dengan skor kemiripan dan kutipan teksnya.")
        out.append(f'<div class="dc-empty">{msg}</div></div>')
        return "".join(out)
    for c in citations:
        score = float(c.get("best_score") or 0)
        pct = max(0, min(100, round(score * 100)))
        cls = "dc-card cited" if c.get("cited") else "dc-card"
        tag = ('<span class="dc-badge final">DISITIR DI JAWABAN</span>' if c.get("cited")
               else '<span class="dc-badge idle">DIAMBIL, TIDAK DISITIR</span>')
        out.append(f'<div class="{cls}"><div class="dc-card-head"><span class="dc-docid">'
                   f'{_e(c.get("doc_id"))}</span>{tag}<span class="dc-ms">skor {score:.2f}</span>'
                   f'</div><div class="dc-title">{_e(c.get("title"))}</div>'
                   f'<div class="dc-bar" role="img" aria-label="skor kemiripan {pct} persen">'
                   f'<span style="width:{pct}%"></span></div>')
        for ch in (c.get("chunks") or [])[:2]:
            ch = ch if len(ch) <= MAX_CHUNK else ch[:MAX_CHUNK].rstrip() + "…"
            out.append(f'<div class="dc-chunk">{_e(ch)}</div>')
        out.append("</div>")
    out.append("</div>")
    return "".join(out)


# ------------------------------------------------------------------ Status alat MCP
def render_tool_status(health: dict | None, tool_stats: dict | None = None,
                       running: str | None = None, extra_note: str = "") -> str:
    health = health or {}
    stats = tool_stats or {}
    if health.get("demo"):
        server = ('<div class="dc-server idle">● Mode demo: memutar ulang rekaman trace M4 '
                  '(tanpa server MCP dan tanpa model)</div>')
    elif health.get("connected"):
        n = len(health.get("tools") or [])
        server = (f'<div class="dc-server ok">● Server MCP terhubung · {n} alat terdaftar'
                  f'{" · " + fmt_ms(health["ms"]) if health.get("ms") is not None else ""}</div>')
    elif health.get("error"):
        server = f'<div class="dc-server error">● Server MCP terputus: {_e(health["error"])}</div>'
    else:
        server = '<div class="dc-server idle">● Server MCP belum diperiksa</div>'
    note = f'<div class="dc-warn">{_e(extra_note)}</div>' if extra_note else ""
    rows = []
    for name in ALL_TOOLS:
        st = stats.get(name, {})
        state = "running" if running == name else st.get("state", "idle")
        calls = st.get("calls", 0)
        err = st.get("errors", 0)
        rows.append(
            f'<tr><td><span class="dc-dot {_e(state)}"></span>{_e(tool_label(name))}</td>'
            f'<td><span class="dc-badge {_e(state)}">{STATE_LABEL.get(state, state)}</span></td>'
            f'<td class="dc-ms">{calls}× · {err} gagal · {fmt_ms(st.get("last_ms"))}</td></tr>')
    return (f'<div class="dc-panel">{server}{note}<table class="dc-tools">'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


# ------------------------------------------------------------------ elemen kecil
def render_metrics(timings: dict | None, n_tools: int = 0) -> str:
    if not timings:
        return '<div class="dc-metrics"></div>'
    ttft = timings.get("ttft_ms")
    return ('<div class="dc-metrics">⏱ Total '
            f'<b>{fmt_ms(timings.get("total_ms"))}</b> · token pertama {fmt_ms(ttft)} · '
            f'model {fmt_ms(timings.get("model_ms"))} · alat {fmt_ms(timings.get("tool_ms"))} '
            f'({n_tools} panggilan)</div>')


def render_header(mode_label: str) -> str:
    return (f'<div class="dc-hero"><div class="dc-logo">🩺</div><div><h1>DelCare</h1>'
            f'<p>Asisten SOP dan logistik rujukan Poliklinik IT Del · Agen ReAct + RAG + MCP</p>'
            f'</div><div class="dc-mode">{_e(mode_label)}</div></div>'
            f'<div class="dc-banner">⚕ Copilot ini <b>tidak</b> mendiagnosis, tidak menentukan '
            f'kategori triase, dan tidak menilai bahaya gejala. Ia hanya mengutip SOP dan membantu '
            f'logistik rujukan. <b>Keputusan akhir ada pada tenaga medis.</b></div>')


# ------------------------------------------------------------------ tampilan chat bergaya aplikasi
def render_brand() -> str:
    """Bilah atas minimalis: hanya nama aplikasi."""
    return ('<div class="dc-brand"><span class="dc-brand-mark">🩺</span>'
            '<span class="dc-brand-name">DelCare</span></div>')


def render_hello() -> str:
    """Tampilan awal (chat masih kosong). Teks statis, tanpa masukan pengguna."""
    return ('<div class="dc-hello"><div class="dc-hello-mark">🩺</div>'
            '<h2>Halo, ada yang bisa dibantu?</h2>'
            '<p>Tanyakan <b>SOP klinik</b>, <b>rujukan RS</b> (setelah dokter menetapkan '
            'kategori), atau <b>jadwal dokter jaga</b>.</p></div>')


def render_status_pill(health: dict | None, mode_label: str = "") -> str:
    """Pill status server MCP yang selalu terlihat di bilah atas."""
    health = health or {}
    if health.get("demo"):
        cls, text = "idle", "MODE DEMO · rekaman M4"
    elif health.get("connected"):
        n = len(health.get("tools") or [])
        cls, text = "ok", f"MCP terhubung · {n} alat"
    elif health.get("error"):
        cls, text = "error", "MCP terputus"
    else:
        cls, text = "idle", "MCP belum diperiksa"
    return (f'<div class="dc-pill {_e(cls)}" title="{_e(mode_label)}">'
            f'<span class="dc-dot {_e(cls)}"></span>{_e(text)}</div>')


def render_footnote() -> str:
    return ('<div class="dc-foot">Copilot tidak mendiagnosis, tidak menentukan kategori triase, '
            'dan tidak menilai bahaya gejala. <b>Keputusan akhir ada pada tenaga medis.</b></div>')


def short_label(text: str, limit: int = 44) -> str:
    """Label pendek untuk chip contoh pertanyaan."""
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"

