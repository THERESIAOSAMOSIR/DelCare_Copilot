# Kontrak event M5: agen streaming <-> antarmuka

`src/agent_stream.run_agent_stream(question, tools, history, ...)` adalah *async generator*.
Setiap `yield` adalah satu `dict` dengan kunci `type`. **Event terakhir selalu `final`**, apa pun
yang terjadi (sukses, ditolak guardrail, galat layanan), sehingga UI tidak perlu menebak akhir aliran.

| type | Kunci | Kapan muncul |
|---|---|---|
| `status` | `message` | Model sibuk/kuota; sedang mencoba ulang |
| `token` | `text` | Potongan teks yang sedang mengalir dari model |
| `thought` | `step`, `text` | Teks yang tadi mengalir ternyata *Thought* sebelum memanggil alat (bukan jawaban); UI memindahkannya ke Thought Trace |
| `tool_start` | `step`, `tool`, `args` | Alat MCP akan dipanggil |
| `tool_end` | `step`, `tool`, `args`, `ok`, `ms`, `observation` | Alat selesai; `observation` memakai kontrak respons M4 (`ok`/`data`/`sources` atau `ok:false`/`error_code`/`message`/`hint`) |
| `error` | `message` | Galat layanan dengan pesan ramah pengguna (kunci API hilang, kuota, dll.) |
| `final` | lihat bawah | Selalu terakhir |

## Event `final`
```json
{
  "type": "final",
  "answer": "teks jawaban akhir (penanda simpul graf sudah dibuang, disclaimer sudah ditambahkan)",
  "question": "pertanyaan setelah sanitasi",
  "citations": [{"doc_id": "SOP-MED-007", "title": "...", "chunks": ["..."],
                 "best_score": 0.77, "cited": true}],
  "unverified": ["SOP-FAR-011"],
  "trace": [{"step": 1, "thought": "", "action": "search_sop_knowledge",
             "args": {"query": "..."}, "observation": {"ok": true}, "ms": 320.5},
            {"step": 2, "thought": "(final)", "action": null, "args": null, "observation": null}],
  "iterations": 2,
  "timings": {"ttft_ms": 800.1, "model_ms": 2100.4, "tool_ms": 320.5, "total_ms": 2500.0},
  "blocked": false,
  "error": null,
  "flags": ["disanitasi"]
}
```
- `trace` berbentuk sama dengan berkas `traces/*.json` milik M4 (ditambah `ms`), sehingga mode demo
  dapat memutar ulang rekaman lama.
- `citations` bersumber dari **observasi alat** `search_sop_knowledge`, bukan dari teks jawaban.
  `cited` = `[doc_id]` muncul di jawaban. `unverified` = disitir di jawaban tetapi tidak pernah diambil.
- `blocked: true` = ditolak guardrail sebelum menyentuh model/alat; `answer` berisi pesan penolakan.
- `error` terisi hanya jika layanan gagal; `answer` tetap berisi pesan ramah.

## Urutan khas
1. Jawaban langsung: `token`* → `final`
2. Dengan alat: (`token`* → `thought`)? → `tool_start` → `tool_end` → ... → `token`* → `final`
3. Ditolak guardrail: `final`
4. Galat layanan: `error` → `final`

## Pembatalan
Tombol Hentikan memanggil `session.stop_requested = True`. `src/ui/handlers.py` memeriksa flag itu
di antara event dan saat menunggu, lalu menutup generator. Giliran yang dihentikan dicatat dengan
`Turn.error = "Dihentikan pengguna"` dan tidak masuk ke memori model.
