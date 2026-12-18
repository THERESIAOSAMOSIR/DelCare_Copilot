"""THERESIA: tema dan CSS dashboard DelCare Copilot (M5).

Palet warna segar, bersih, dan profesional (Clinical Sky & Deep Teal), tanpa kesan norak.
Dilengkapi tata letak sidebar riwayat chat di kiri, area percakapan di tengah, dan panel detail
(Trace, Sumber SOP, Alat MCP) di kanan.
"""
from __future__ import annotations

import gradio as gr

CSS = """
:root {
  --dc-bg: #f4f7fb; --dc-surface: #ffffff; --dc-surface-2: #eaf0f6; --dc-border: #d8e2ec;
  --dc-text: #16202a; --dc-muted: #5c6f82;
  --dc-accent: #0f766e; --dc-accent-hover: #0b5c56; --dc-accent-soft: #e0f2f1;
  --dc-user: #e6eff6; --dc-shadow: 0 2px 10px rgba(15, 45, 75, .06);
  --dc-ok-bg: #dcfce7; --dc-ok-fg: #166534;
  --dc-err-bg: #fee2e2; --dc-err-fg: #991b1b;
  --dc-run-bg: #fef3c7; --dc-run-fg: #92400e;
  --dc-idle-bg: #e2e8f0; --dc-idle-fg: #334155;
}
.dark {
  --dc-bg: #0f172a; --dc-surface: #1e293b; --dc-surface-2: #273449; --dc-border: #334155;
  --dc-text: #f1f5f9; --dc-muted: #94a3b8;
  --dc-accent: #2dd4bf; --dc-accent-hover: #5eead4; --dc-accent-soft: #134e4a;
  --dc-user: #1f334a; --dc-shadow: 0 2px 12px rgba(0, 0, 0, .35);
  --dc-ok-bg: #14532d; --dc-ok-fg: #86efac;
  --dc-err-bg: #7f1d1d; --dc-err-fg: #fca5a5;
  --dc-run-bg: #78350f; --dc-run-fg: #fde68a;
  --dc-idle-bg: #334155; --dc-idle-fg: #cbd5e1;
}
html, body { background: var(--dc-bg) !important; overflow-x: hidden; }
.gradio-container {
  --body-background-fill: var(--dc-bg); --background-fill-primary: var(--dc-surface);
  --background-fill-secondary: var(--dc-surface-2); --block-background-fill: transparent;
  --block-border-color: transparent; --block-border-width: 0px;
  --border-color-primary: var(--dc-border); --body-text-color: var(--dc-text);
  --body-text-color-subdued: var(--dc-muted); --input-background-fill: transparent;
  --input-border-color: transparent; --input-border-width: 0px; --input-shadow: none;
  --input-shadow-focus: none; --input-border-color-focus: transparent;
  --button-primary-background-fill: var(--dc-accent);
  --button-primary-background-fill-hover: var(--dc-accent-hover);
  --button-primary-text-color: #ffffff; --button-primary-border-color: transparent;
  --button-secondary-background-fill: var(--dc-surface);
  --button-secondary-background-fill-hover: var(--dc-surface-2);
  --button-secondary-text-color: var(--dc-text); --button-secondary-border-color: var(--dc-border);
  --button-cancel-background-fill: var(--dc-surface); --button-cancel-text-color: var(--dc-text);
  --button-cancel-border-color: var(--dc-border);
  --button-cancel-background-fill-hover: var(--dc-surface-2);
  --color-accent: var(--dc-accent); --color-accent-soft: var(--dc-accent-soft);
  --body-text-size: 15px;
  max-width: none !important; width: 100% !important; min-width: 0 !important;
  padding: 0 !important; margin: 0 !important; background: var(--dc-bg);
  color: var(--dc-text); box-sizing: border-box;
}
footer, .gradio-container > footer { display: none !important; }
.gradio-container .app { padding: 0 !important; }
.gradio-container main.contain, .gradio-container main.contain > .column { gap: 0 !important; }
.gradio-container .tabs, .gradio-container .tab-wrapper { min-width: 0; max-width: 100%; }
.gradio-container button { min-width: 0; }
.gradio-container .block, .gradio-container .form { box-shadow: none; }

/* ---------- bilah atas ---------- */
#dc-top { align-items: center !important; gap: 10px !important; flex-wrap: nowrap !important;
  padding: 10px 18px; border-bottom: 1px solid var(--dc-border); background: var(--dc-surface); }
.dc-brand { display: flex; align-items: center; gap: 8px; font-weight: 700; font-size: 1.04rem;
  color: var(--dc-text); letter-spacing: -0.01em; }
.dc-brand-mark { font-size: 1.15rem; line-height: 1; color: var(--dc-accent); }
.dc-pill { display: inline-flex; align-items: center; gap: 7px; padding: 4px 12px;
  border-radius: 999px; font-size: .78rem; font-weight: 600; white-space: nowrap;
  background: var(--dc-idle-bg); color: var(--dc-idle-fg); }
.dc-pill.ok { background: var(--dc-ok-bg); color: var(--dc-ok-fg); }
.dc-pill.error { background: var(--dc-err-bg); color: var(--dc-err-fg); }
#dc-home, #dc-newchat { border-radius: 999px !important; font-size: .83rem !important;
  font-weight: 600 !important; border: 1px solid var(--dc-border) !important;
  background: var(--dc-bg) !important; color: var(--dc-text) !important; }
#dc-home:hover, #dc-newchat:hover { border-color: var(--dc-accent) !important;
  color: var(--dc-accent) !important; background: var(--dc-accent-soft) !important; }

/* ---------- badan: sidebar + kolom chat + panel kanan ---------- */
#dc-body { gap: 0 !important; flex-wrap: nowrap !important; align-items: stretch !important; }

/* sidebar kiri */
#dc-sidebar { flex: 0 0 250px !important; max-width: 260px; min-width: 220px !important;
  background: var(--dc-surface); border-right: 1px solid var(--dc-border);
  padding: 14px 12px; height: calc(100vh - 64px); overflow-y: auto;
  display: flex; flex-direction: column; gap: 8px; }
.dc-side-head { font-size: .76rem; font-weight: 700; text-transform: uppercase;
  letter-spacing: 0.05em; color: var(--dc-muted); padding: 2px 6px 6px;
  border-bottom: 1px solid var(--dc-border); }
.dc-side-empty { font-size: .82rem; color: var(--dc-muted); line-height: 1.5;
  padding: 10px 6px; }
#dc-history-list .wrap { display: flex !important; flex-direction: column !important;
  gap: 6px !important; }
#dc-history-list label { width: 100% !important; margin: 0 !important;
  padding: 9px 11px !important; border-radius: 10px !important;
  border: 1px solid transparent !important; background: transparent !important;
  color: var(--dc-text) !important; font-size: .84rem !important; font-weight: 500 !important;
  cursor: pointer; transition: background .15s, border-color .15s; }
#dc-history-list label:hover { background: var(--dc-surface-2) !important; }
#dc-history-list label.selected { background: var(--dc-accent-soft) !important;
#dc-history-list label {
  /* ...kode lama tetap sama... */
  white-space: nowrap !important;
  overflow: hidden !important;
  text-overflow: ellipsis !important;
  display: block !important;
}
  border-color: var(--dc-accent) !important; color: var(--dc-accent) !important;
  font-weight: 600 !important; }
#dc-history-list input[type="radio"] { display: none !important; }
#dc-clear-hist { margin-top: auto !important; border-radius: 8px !important;
  font-size: .78rem !important; color: var(--dc-muted) !important;
  background: transparent !important; border: 1px solid var(--dc-border) !important; }
#dc-clear-hist:hover { color: var(--dc-err-fg) !important; border-color: var(--dc-err-fg) !important;
  background: var(--dc-err-bg) !important; }

/* kolom percakapan utama */
#dc-main { max-width: 860px; margin: 0 auto !important; padding: 8px 18px 6px; min-width: 0;
  height: calc(100vh - 64px); min-height: 460px; flex-wrap: nowrap !important; }
#dc-main > #dc-chat { flex: 1 1 0 !important; min-height: 120px !important;
  height: auto !important; max-height: none !important; overflow: hidden; }
#dc-main > #dc-chat > div, #dc-chat .wrapper, #dc-chat .bubble-wrap {
  height: 100% !important; max-height: 100% !important; }
#dc-chat .bubble-wrap { overflow-y: auto; }
#dc-main > * { flex-shrink: 0; }
#dc-main > #dc-chat { flex-shrink: 1; }
#dc-chat { background: transparent !important; border: none !important; }
#dc-chat .bubble-wrap, #dc-chat .message-wrap { background: transparent !important; }
#dc-chat .message { font-size: 15px; line-height: 1.6; border-radius: 16px; }
#dc-chat .bubble-wrap { padding-top: 8px; }
#dc-chat .message.user, #dc-chat .user .message {
  background: var(--dc-user) !important; border: 1px solid var(--dc-border) !important;
  color: var(--dc-text) !important; }
#dc-chat .message.bot, #dc-chat .bot .message, #dc-chat .bot-row .message {
  background: var(--dc-surface) !important; border: 1px solid var(--dc-border) !important;
  color: var(--dc-text) !important; padding: 12px 16px !important; max-width: 100%;
  box-shadow: 0 1px 2px rgba(15, 45, 75, .04); }
#dc-chat .icon-button-wrapper.top-panel, #dc-chat .top-panel { display: none !important; }
#dc-chat .placeholder-content, #dc-chat .placeholder { background: transparent; }
.dc-hello { text-align: center; padding: 7vh 12px 0; color: var(--dc-text); }
.dc-hello-mark { font-size: 2rem; color: var(--dc-accent); }
.dc-hello h2 { margin: 8px 0 6px; font-size: 1.55rem; font-weight: 700; letter-spacing: -0.02em; }
.dc-hello p { margin: 0 auto; max-width: 520px; color: var(--dc-muted); }

/* contoh pertanyaan */
#dc-examples { gap: 8px !important; flex-wrap: wrap !important; justify-content: center;
  padding: 6px 0 12px; }
.dc-chip { flex: 0 1 auto !important; width: auto !important; max-width: 46%;
  border-radius: 999px !important; font-size: .82rem !important; padding: 7px 14px !important;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--dc-text) !important;
  background: var(--dc-surface) !important; border: 1px solid var(--dc-border) !important; }
.dc-chip:hover { border-color: var(--dc-accent) !important; color: var(--dc-accent) !important;
  background: var(--dc-accent-soft) !important; }

/* baris metrik + tombol fitur */
#dc-bar { align-items: center !important; gap: 6px !important; flex-wrap: wrap !important;
  padding: 4px 2px; }
.dc-metrics { font-size: .78rem; color: var(--dc-muted); min-height: 1.3em; }
.dc-feat { flex: 0 0 auto !important; width: auto !important; border-radius: 999px !important;
  font-size: .8rem !important; font-weight: 600 !important; padding: 5px 13px !important;
  background: var(--dc-surface) !important; color: var(--dc-text) !important;
  border: 1px solid var(--dc-border) !important; }
.dc-feat:hover, .dc-feat.dc-on { border-color: var(--dc-accent) !important;
  color: var(--dc-accent) !important; background: var(--dc-accent-soft) !important; }

/* kotak input melayang */
#dc-composer { align-items: center !important; gap: 8px !important; flex-wrap: nowrap !important;
  background: var(--dc-surface); border: 1px solid var(--dc-border); border-radius: 20px;
  padding: 8px 10px 8px 16px; box-shadow: var(--dc-shadow); }
#dc-composer:focus-within { border-color: var(--dc-accent); }
#dc-input textarea { background: transparent !important; border: none !important;
  box-shadow: none !important; font-size: 15px; color: var(--dc-text) !important; }
#dc-input, #dc-input > label { border: none !important; background: transparent !important;
  box-shadow: none !important; padding: 0 !important; }
#dc-send, #dc-stop { flex: 0 0 auto !important; width: auto !important; min-width: 88px !important;
  border-radius: 14px !important; font-weight: 600; }
#dc-staff { margin-top: 6px; border: none !important; background: transparent !important; }
#dc-staff .label-wrap { font-size: .8rem; color: var(--dc-muted); padding: 4px 6px; }
.dc-foot { text-align: center; font-size: .74rem; color: var(--dc-muted); padding: 4px 8px 10px; }

/* panel kanan */
#dc-drawer { flex: 0 0 400px !important; flex-wrap: nowrap !important;
  display: flex; flex-direction: column; min-width: 320px !important; max-width: 460px;
  border-left: 1px solid var(--dc-border); background: var(--dc-surface);
  padding: 12px 14px 14px; overflow-y: auto; max-height: calc(100vh - 64px); }
#dc-drawer-head { align-items: center !important; flex-wrap: nowrap !important; }
.dc-drawer-title { font-weight: 700; font-size: .95rem; }
#dc-close { max-width: 38px; border-radius: 999px !important; }

/* ---------- isi panel (trace, sumber, status alat) ---------- */
.dc-panel { font-size: .9rem; line-height: 1.45; color: var(--dc-text); }
.dc-empty { padding: 22px 10px; text-align: center; color: var(--dc-muted); font-size: .9rem; }
.dc-turn { border: 1px solid var(--dc-border); border-radius: 12px; margin-bottom: 10px;
  background: var(--dc-bg); overflow: hidden; }
.dc-turn > summary { cursor: pointer; padding: 9px 12px; font-weight: 600; list-style: none;
  display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.dc-turn > summary::-webkit-details-marker { display: none; }
.dc-turn > summary::before { content: "▸"; color: var(--dc-accent); transition: transform .15s; }
.dc-turn[open] > summary::before { transform: rotate(90deg); }
.dc-meta { font-weight: 400; color: var(--dc-muted); font-size: .8rem; }
.dc-q { padding: 0 12px 6px; font-size: .84rem; color: var(--dc-muted); font-style: italic; }
.dc-steps { list-style: none; margin: 0; padding: 0 12px 10px; }
.dc-step { position: relative; padding: 8px 10px 8px 12px; margin-top: 8px; border-radius: 10px;
  background: var(--dc-surface); border-left: 4px solid #94a3b8; }
.dc-step.ok { border-left-color: #16a34a; }
.dc-step.error { border-left-color: #dc2626; }
.dc-step.running { border-left-color: #d97706; }
.dc-step.final { border-left-color: var(--dc-accent); }
.dc-step-head { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; font-weight: 600; }
.dc-thought, .dc-obs { margin-top: 4px; font-size: .84rem; }
.dc-thought { color: var(--dc-muted); }
.dc-label { font-weight: 600; color: var(--dc-accent); }
.dc-step code, .dc-step pre { font-size: .78rem; background: var(--dc-surface-2); padding: 1px 5px;
  border-radius: 5px; word-break: break-word; white-space: pre-wrap; }
.dc-step pre { padding: 6px 8px; max-height: 180px; overflow: auto; }
.dc-step details summary { cursor: pointer; font-size: .78rem; color: var(--dc-muted);
  margin-top: 4px; }
.dc-badge { display: inline-block; padding: 1px 9px; border-radius: 999px; font-size: .72rem;
  font-weight: 600; }
.dc-badge.ok { background: var(--dc-ok-bg); color: var(--dc-ok-fg); }
.dc-badge.error { background: var(--dc-err-bg); color: var(--dc-err-fg); }
.dc-badge.running { background: var(--dc-run-bg); color: var(--dc-run-fg); }
.dc-badge.idle { background: var(--dc-idle-bg); color: var(--dc-idle-fg); }
.dc-badge.final { background: var(--dc-accent-soft); color: var(--dc-accent); }
.dc-ms { font-weight: 400; font-size: .76rem; color: var(--dc-muted); }
.dc-card { border: 1px solid var(--dc-border); border-radius: 12px; padding: 10px 12px;
  margin-bottom: 10px; background: var(--dc-bg); }
.dc-card.cited { border-color: var(--dc-accent); box-shadow: 0 0 0 1px var(--dc-accent) inset; }
.dc-card-head { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.dc-docid { font-family: ui-monospace, monospace; font-weight: 700; color: var(--dc-accent); }
.dc-title { margin: 3px 0 6px; font-size: .86rem; color: var(--dc-muted); }
.dc-bar { height: 6px; border-radius: 999px; background: var(--dc-surface-2); overflow: hidden; }
.dc-bar > span { display: block; height: 100%; background: var(--dc-accent); }
.dc-chunk { margin-top: 6px; font-size: .82rem; padding: 7px 9px; border-radius: 8px;
  background: var(--dc-surface); border-left: 3px solid var(--dc-accent-soft); }
.dc-warn { padding: 8px 12px; border-radius: 10px; margin-bottom: 10px; font-size: .84rem;
  background: var(--dc-err-bg); color: var(--dc-err-fg); }
.dc-tools { width: 100%; border-collapse: collapse; font-size: .86rem; }
.dc-tools td { padding: 7px 6px; border-bottom: 1px solid var(--dc-border); }
.dc-dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; background: #94a3b8;
  margin-right: 6px; }
.dc-dot.ok { background: #16a34a; } .dc-dot.error { background: #dc2626; }
.dc-dot.running { background: #d97706; animation: dcpulse 1s infinite; }
.dc-pill .dc-dot { margin-right: 0; }
@keyframes dcpulse { 0%,100% { opacity: 1 } 50% { opacity: .35 } }
.dc-server { padding: 9px 12px; border-radius: 10px; margin-bottom: 10px; font-weight: 600; }
.dc-server.ok { background: var(--dc-ok-bg); color: var(--dc-ok-fg); }
.dc-server.error { background: var(--dc-err-bg); color: var(--dc-err-fg); }
.dc-server.idle { background: var(--dc-idle-bg); color: var(--dc-idle-fg); }

/* ---------- layar sempit ---------- */
@media (max-width: 960px) {
  #dc-sidebar { display: none !important; }
  #dc-top { padding: 8px 12px; }
  #dc-main { padding: 6px 10px 4px; }
  .dc-chip { max-width: 100%; }
  #dc-drawer { position: fixed; inset: 0; z-index: 60; max-width: none; max-height: none;
    flex: none !important; width: 100% !important; border-left: none; }
  .dc-pill { font-size: .72rem; padding: 3px 9px; }
  #dc-send, #dc-stop { min-width: 70px !important; }
}
"""


def get_theme():
    """Tema dasar Gradio yang netral; warna sebenarnya diatur oleh variabel --dc-* di CSS."""
    try:
        return gr.themes.Base(primary_hue="teal", secondary_hue="slate", neutral_hue="slate")
    except Exception:  # noqa: BLE001
        return None