# DelCare Copilot

**Sistem Pendukung Keputusan Cerdas untuk Layanan Klinik Kampus IT Del**
Proyek Akhir PjBL mata kuliah Kecerdasan Buatan, Program Studi Sarjana Sistem Informasi, Institut Teknologi Del (Kelompok 03).

DelCare Copilot membantu petugas Poliklinik IT Del menelusuri alur layanan dan rujukan, menyusun jadwal
jaga, mencari isi SOP resmi, dan menanyakan semuanya lewat asisten percakapan yang menampilkan
alasan di balik setiap jawaban. Proyek dibangun bertahap dalam lima milestone, dan setiap milestone
dipakai oleh milestone berikutnya.

> **Batas peran agen.** Agen tidak menentukan kategori triase, tidak mendiagnosis, dan tidak menilai
> bahaya suatu gejala. Kategori ditetapkan tenaga medis; agen hanya mengutip SOP dan membantu logistik
> (RS tujuan, jadwal jaga, ketersediaan RS). Keputusan akhir ada pada tenaga medis.

---

## Ringkasan lima milestone

| M | Topik | Teknik utama | Modul | Rilis |
|---|---|---|---|---|
| 1 | Baseline pencarian alur triase dan rujukan | Problem framing, PEAS, UCS, A* dengan heuristik admissible | `src/graph_data.py`, `src/search/` | |
| 2 | Penjadwalan shift dokter dan perawat | CSP: AC-3, Backtracking, MRV, LCV, Forward Checking | `src/csp/` | `v0.2-milestone2` |
| 3 | Basis pengetahuan vektor dan pencarian semantik | Chunking, embedding multibahasa, ChromaDB, ambang relevansi | `src/knowledge/`, `data/` | `v0.3-milestone3` |
| 4 | Agen cerdas dan server alat | Server FastMCP (4 alat), agen ReAct Gemini, sitasi SOP | `src/mcp_server.py`, `src/tools/`, `src/agent_core.py` | `v0.4-milestone4` |
| 5 | Dashboard web interaktif | Gradio, streaming, Thought Trace, status alat MCP, guardrail | `app.py`, `src/ui/`, `src/agent_stream.py` | `v0.5-milestone5` |

## Arsitektur

```mermaid
flowchart TD
    U["Petugas klinik (browser)"] --> UI["Dashboard Gradio<br/>src/ui/ (M5)"]
    UI --> G["Guardrail input<br/>src/guardrails.py"]
    G --> AG["Agen ReAct streaming<br/>src/agent_stream.py"]
    AG <--> LLM["Gemini 3.5 Flash-Lite<br/>(google-genai)"]
    AG --> GW["Tool gateway<br/>src/tool_gateway.py"]
    GW --> MCP["Server FastMCP<br/>src/mcp_server.py (M4)"]
    MCP --> T1["search_sop_knowledge"]
    MCP --> T2["get_referral_route"]
    MCP --> T3["get_staff_on_duty"]
    MCP --> T4["check_hospital_availability"]
    T1 --> KB[("ChromaDB<br/>korpus SOP (M3)")]
    T2 --> AS["A* rujukan (M1)"]
    T3 --> DB[("SQLite<br/>jadwal hasil CSP (M2)")]
    T4 --> DB
    AG -. event .-> UI
```

Setiap lapis memakai hasil milestone sebelumnya: alat rujukan memanggil A* dari M1, jadwal jaga berasal
dari solver CSP M2, pencarian SOP memakai basis vektor M3, dan semuanya dibungkus agen M4 lalu
ditampilkan oleh antarmuka M5.

## Struktur repositori

```text
DelCare_Copilot/
├── app.py                      # peluncur dashboard (M5)
├── pyproject.toml, uv.lock     # dependensi (dikelola uv)
├── .env.example                # contoh GEMINI_API_KEY
├── data/
│   ├── raw_docs/               # 12 dokumen SOP/regulasi (M3)
│   ├── chroma_db/              # indeks vektor persisten (M3)
│   └── business.db             # SQLite sintetis: rumah sakit dan jadwal jaga (M4)
├── src/
│   ├── graph_data.py           # graf ruang keadaan 22 node dan bobot biaya (M1)
│   ├── search/                 # ucs.py, astar.py, heuristics.py (M1)
│   ├── csp/                    # model, ac3, backtracking, solver, benchmark (M2)
│   ├── knowledge/              # chunking, vector_store, retriever (M3)
│   ├── tools/                  # empat alat bisnis + kontrak respons (M4)
│   ├── mcp_server.py           # server FastMCP (M4)
│   ├── agent_core.py           # agen ReAct sinkron + skenario S1-S5 (M4)
│   ├── agent_stream.py         # agen ReAct streaming asinkron (M5)
│   ├── tool_gateway.py         # koneksi MCP bersama dengan timeout dan reconnect (M5)
│   ├── session.py              # sesi multi-turn dengan memori terbatas (M5)
│   ├── guardrails.py           # sanitasi dan deteksi prompt injection (M5)
│   ├── citations.py            # ekstraksi dan verifikasi sitasi (M5)
│   ├── observability.py        # log JSONL tanpa teks pertanyaan (M5)
│   ├── ui/                     # tema, render, handler, layout, mode demo (M5)
│   └── cli.py                  # CLI M1-M3
├── scripts/                    # init_business_db.py (M4), e2e_check.py (M5)
├── benchmarks/                 # evaluasi semantik (M3), temu balik (M4), latensi E2E (M5)
├── traces/                     # rekaman thought trace skenario S1-S5 (M4)
├── docs/                       # diagram graf, arsitektur 5 lapis, kontrak event M5
└── tests/                      # pytest untuk semua milestone
```

## Mulai cepat

Prasyarat: Python >= 3.11 dan [uv](https://docs.astral.sh/uv/). Antarmuka memakai Gradio 6 (`gradio>=6.0,<7`).

```bash
uv sync
cp .env.example .env                          # Windows: copy .env.example .env, lalu isi GEMINI_API_KEY
uv run python scripts/init_business_db.py     # sekali saja, jika data/business.db belum ada
uv run python -m src.cli --index-kb           # sekali saja, jika data/chroma_db belum terindeks

uv run python app.py                          # dashboard di http://127.0.0.1:7860
uv run python app.py --demo                   # mode demo offline tanpa API key
uv run pytest -v                              # seluruh tes
```

---

## Milestone 1: Baseline pencarian alur triase dan rujukan

**Masalah.** Alur pasien dari pendaftaran sampai selesai (rawat jalan atau rujukan RS_A, RS_B, RS_C)
dimodelkan sebagai ruang keadaan agar jalur penanganan yang paling efisien dan aman dapat dicari otomatis.

- **Formulasi (X, A, T, G, C):** state gabungan tahap layanan dan kategori triase (22 node, mis.
  `TRIASE_MERAH`, `KEPUTUSAN_RUJUK_MERAH`, `SELESAI_RUJUK_A`); aksi berupa pindah tahap atau memilih RS;
  biaya dalam menit-ekuivalen, mencakup waktu tunggu, waktu tempuh, dan penalti risiko keterlambatan
  kasus urgen.
- **Algoritma:** Uniform Cost Search dan A* dengan `heapq`, penelusuran graf dengan explored set.
  Heuristik A* admissible dan consistent (dibuktikan secara matematis di laporan dan diuji secara empiris
  terhadap biaya optimal semua node).
- **Hasil contoh** (`MERAH` dari `PENDAFTARAN`): lintasan sama dan biaya sama 24,0 menit-ekuivalen;
  UCS mengekspansi 11 node, A* hanya 10.
- **Dokumen:** PEAS dan klasifikasi lingkungan ada di laporan; diagram graf di `docs/diagram_graf.png`
  dan arsitektur 5 lapis di `docs/arsitektur_5layer.png`.

```bash
uv run python -m src.cli --compare
uv run python -m src.cli --start TRIASE_MERAH --algo astar
uv run python -m src.cli                      # mode interaktif lewat menu
```

## Milestone 2: CSP penjadwalan shift petugas medis

**Masalah.** Menyusun jadwal Senin sampai Jumat, dua shift (Pagi 08-12, Sore 13-17), dengan 1 dokter dan
2 perawat per shift, di bawah batasan kualifikasi, cuti, dan pemerataan beban.

- **Formulasi CSP = (X, D, C):** variabel per slot kerja, domain berupa himpunan petugas yang dipangkas
  batasan unary, dan batasan C1 sampai C7:
  C1 kualifikasi sesuai peran, C2 tidak sedang cuti, C3/C4 satu petugas maksimal satu slot per hari,
  C5 selisih beban antar petugas sejenis dibatasi, C6 maksimum shift per minggu, C7 semua slot terisi.
- **Solver:** AC-3 untuk konsistensi busur, Backtracking dengan MRV, LCV, dan Forward Checking; setiap
  solusi diverifikasi ulang secara independen terhadap C1 sampai C7.
- **Benchmark:** `src/csp/benchmark.py` membandingkan konfigurasi heuristik pada instans sintetis.
- Hasil jadwal dipakai oleh alat `get_staff_on_duty` di M4.

```bash
uv run python -m src.csp.solver
uv run python -m src.csp.solver --doctors 5 --nurses 12 --weeks 2
uv run python -m src.csp.solver --leave D1:4 --leave N2:2
uv run python -m src.csp.solver --no-mrv --no-lcv        # matikan heuristik untuk perbandingan
```

## Milestone 3: Basis pengetahuan vektor dan pencarian semantik

**Masalah.** Petugas butuh akses cepat ke SOP resmi. Korpus dijadikan indeks vektor agar bisa dicari
dengan bahasa sehari-hari.

Korpus (12 dokumen di `data/raw_docs/`):

| ID | Isi |
|---|---|
| SOP-TRG-001 / 002 / 003 | Triase MERAH, KUNING, HIJAU |
| SOP-ADM-004 | Registrasi dan verifikasi identitas pasien |
| SOP-RUJ-005 | Kriteria dan alur rujukan RS mitra |
| SOP-EVK-006 | Ambulans dan evakuasi |
| SOP-MED-007 / 008 / 009 | Asma akut dan gangguan napas; sinkop, hipoglikemia, dehidrasi; trauma dan fraktur |
| SOP-OBS-010 | Ruang observasi sementara |
| SOP-FAR-011 | Obat kedaruratan terbatas |
| POL-PDP-012 | Kerahasiaan dan pelindungan data pribadi (UU PDP) |

Sumber hukum: UU No. 17/2023, UU No. 27/2022, Permenkes No. 9/2014, 16/2024, 24/2022, SISRUTE, dan
pedoman WHO ETAT.

- **Pipeline:** chunking sadar kata (`chunk_size=500`, `overlap=100`) menghasilkan 79 chunk; judul dan
  kategori dokumen ditambahkan di awal teks chunk; embedding
  `paraphrase-multilingual-MiniLM-L12-v2`; penyimpanan ChromaDB dengan cosine similarity.
- **Guardrail relevansi:** skor tertinggi di bawah **0,45** dianggap di luar domain dan ditolak.
- **Hasil benchmark** (6 kueri: 4 relevan, 2 di luar domain): Top-1 1/4, Top-3 3/4, penolakan kueri
  di luar domain 2/2. Analisis kegagalan (kueri awam, ambang yang tegas) ada di laporan M3 dan
  `benchmarks/results/retrieval_m4.csv`.

```bash
uv run python -m src.cli --index-kb
uv run python -m src.cli --query "pasien pingsan tidak sadar di lapangan"
uv run python -m src.cli --query "jadwal bayar uang kuliah semester baru"   # di luar domain
uv run python -m benchmarks.run_semantic_eval
```

## Milestone 4: Server alat FastMCP dan agen ReAct

**Masalah.** Menyatukan M1 sampai M3 menjadi agen yang bernalar, mencari pengetahuan, dan bertindak.

| Alat MCP | Fungsi | Sumber |
|---|---|---|
| `search_sop_knowledge` | Mencari potongan SOP (status `ACCEPTED` atau `REJECTED_OOD`) | ChromaDB (M3) |
| `get_referral_route` | RS rujukan paling efisien; menolak jika kategori belum dikonfirmasi tenaga medis | A* (M1) |
| `get_staff_on_duty` | Dokter dan perawat jaga per hari dan shift | SQLite dari CSP (M2) |
| `check_hospital_availability` | Status dan kapasitas RS mitra | SQLite sintetis |

- **Kontrak respons seragam:** `{ok: true, data, sources}` atau `{ok: false, error_code, message, hint}`
  dengan kode `INVALID_ARGUMENT`, `CATEGORY_NOT_CONFIRMED`, `NOT_FOUND`, `INTERNAL_ERROR`.
  Validasi Pydantic dua lapis, akses data hanya-baca, dan alat tidak pernah crash.
- **Agen ReAct:** Gemini 3.5 Flash-Lite lewat `google-genai`, siklus Thought, Action, Observation, batas
  6 iterasi, koreksi diri dari galat terstruktur, maksimal 2 percobaan ulang per alat.
- **Grounded generation:** klaim klinis wajib bersitasi `[doc_id]`; kueri di luar domain ditolak; disclaimer
  "keputusan akhir ada pada tenaga medis" selalu ada.
- **Umpan balik yang ditindaklanjuti:** agen tidak lagi menentukan kategori atau bahaya; alat rujukan
  menolak kategori yang belum dikonfirmasi; perbaikan indeks temu balik diukur ulang.
- **Bukti:** lima skenario thought trace di `traces/` (S1 multi-langkah, S2 hanya SOP, S3 koreksi diri,
  S4 di luar domain, S5 menolak menentukan kategori).

```bash
uv run python scripts/init_business_db.py
uv run pytest tests/test_mcp_tools.py tests/test_agent.py -v
uv run python -m src.agent_core --mock "tes"      # agen dengan alat palsu
uv run python -m src.agent_core --scenarios       # S1-S5 dengan Gemini asli (butuh API key)
```

## Milestone 5: Dashboard Gradio

**Masalah.** Membungkus pipeline M1 sampai M4 menjadi aplikasi web yang transparan dan stabil untuk
petugas klinik. Tidak ada algoritma AI baru; yang ditambahkan adalah antarmuka, keandalan, dan keamanan.

| Fitur | Keterangan |
|---|---|
| Antarmuka chat | Satu kolom percakapan bergaya aplikasi chat, kotak kirim selalu terlihat tanpa scroll, tema terang dan gelap, tampil baik di layar HP |
| Streaming token | Jawaban tampil bertahap (generator asinkron `run_agent_stream`) |
| Thought Trace | Tombol **Trace** membuka panel kanan: Thought, Action, Observation, waktu tiap alat |
| Panel Sumber SOP | Tombol **Sumber SOP** membuka dokumen, skor kemiripan, kutipan; sitasi tak terverifikasi ditandai |
| Status alat MCP | Penanda status MCP selalu terlihat di bilah atas; tombol **Alat MCP** membuka rincian tiap alat (siaga, berjalan, ok, gagal), jumlah panggilan, latensi |
| Memori multi-turn | Riwayat per sesi browser, dibatasi 6 giliran atau 6000 karakter |
| Guardrail input | Sanitasi, deteksi prompt injection, pembatas `<<<USER_INPUT>>>` |
| Kontrol pengguna | Hentikan (menggantikan Kirim saat agen bekerja), Percakapan baru, contoh pertanyaan sekali klik, konfirmasi kategori oleh petugas lewat "Opsi petugas" (opsional) |
| Observabilitas | Log JSONL per giliran tanpa teks pertanyaan, di `logs/` |
| Mode demo | `--demo` memutar ulang rekaman trace M4 tanpa API key; hanya enam contoh pertanyaan yang bisa dijawab |

**Cara kerja antarmuka.** Alur satu giliran: pesan petugas -> guardrail -> agen streaming -> token tampil
di gelembung jawaban. Selama itu, panel kanan (Trace, Sumber SOP, Alat MCP) diperbarui di belakang layar
dan baru terlihat ketika petugas menekan tombol fiturnya. Panel dapat ditutup dengan tombol tutup,
dan pada layar sempit tampil menutupi seluruh halaman.

Kontrak event antara agen dan antarmuka ada di `docs/m5_event_contract.md`.

```bash
uv run python app.py                          # http://127.0.0.1:7860
uv run python app.py --demo
uv run python app.py --port 7861              # jika port 7860 masih terpakai proses lama
uv run python app.py --share                  # tautan publik sementara
uv run python scripts/e2e_check.py            # uji ujung-ke-ujung dan latensi -> benchmarks/results/m5_e2e_latency.csv
```

Mode asli membutuhkan `GEMINI_API_KEY` di berkas `.env` (jangan di-commit; sudah masuk `.gitignore`).
Tanpa kunci, aplikasi menampilkan pesan ramah dan mode `--demo` tetap dapat dipakai.
Permintaan pertama ke pencarian SOP lebih lambat karena memuat model embedding; aplikasi
memanaskannya otomatis saat halaman dibuka.

## Pengujian dan kualitas kode

```bash
uv run pytest -v          # tes semua milestone, tanpa jaringan (Gemini diganti model palsu)
uv run ruff check .       # lint (line length 100)
```

| Cakupan | Berkas tes |
|---|---|
| M1 | `test_ucs.py`, `test_astar.py`, `test_admissibility.py` |
| M2 | `test_csp_core.py`, `test_csp_edge_cases.py`, `test_csp_benchmark.py` |
| M3 | `test_chunking.py`, `test_vector_store.py`, `test_retrieval.py` |
| M4 | `test_mcp_tools.py`, `test_agent.py` |
| M5 | `test_session.py`, `test_tool_gateway.py`, `test_agent_stream.py`, `test_guardrails.py`, `test_citations.py`, `test_observability.py`, `test_ui_render.py`, `test_ui_handlers.py`, `test_replay.py`, `test_e2e_check.py` |

Tes M3 memuat model embedding sehingga lebih lambat pada kali pertama.

## Keamanan, etika, dan privasi

- **Human-in-the-loop:** kategori triase ditetapkan tenaga medis; agen tidak mendiagnosis dan tidak
  menilai bahaya gejala.
- **Anti prompt injection:** input disanitasi, dicek pola injeksi (Indonesia dan Inggris), lalu dibungkus
  pembatas dan diperlakukan model sebagai data.
- **Keluaran aman:** semua teks dari model dan alat di-escape sebelum tampil sebagai HTML.
- **Pelindungan data pribadi (UU No. 27/2022):** data pada repositori sintetis (kode samaran D1, N1);
  log observabilitas hanya menyimpan panjang dan hash pendek pertanyaan.
- **Grounding:** sitasi diverifikasi terhadap hasil alat, bukan terhadap teks yang ditulis model.

## Keterbatasan

1. Data rumah sakit dan jadwal jaga sintetis, belum divalidasi Poliklinik IT Del; bobot graf rujukan
   adalah estimasi.
2. Kriteria klinis bersumber dari dokumen resmi di korpus dan belum ditinjau dokter.
3. Temu balik masih dense retrieval tanpa BM25 hibrida; Top-1 baru 1/4 pada benchmark 6 kueri, dan kueri
   awam bisa ditolak ambang.
4. Gemini 3.5 Flash-Lite sering memanggil alat tanpa menulis Thought, sehingga trace diisi dari Action dan
   Observation.
5. Memori percakapan berupa pasangan pertanyaan dan jawaban, bukan seluruh rantai alat.
6. Kuota Gemini versi gratis dibatasi per menit; aplikasi mencoba ulang lalu menampilkan pesan ramah.
7. Deteksi injeksi berbasis pola, bukan jaminan terhadap serangan baru.

## Tim (Kelompok 03)

| Anggota | Peran |
|---|---|
| Angga B.P. Sianipar | Data & Knowledge Engineer |
| Theresia Oktaviani Samosir | Integration & Interface Engineer, QA, Evaluation & Ethics Lead |
| Enjel Ayuti Napitupulu | AI Architect & Model Lead |

Dosen pengampu: Samuel Indra Gunawan Situmeang. Riwayat kontribusi per anggota: `git shortlog -sn`
atau halaman [commits](https://github.com/THERESIAOSAMOSIR/DelCare_Copilot/commits/main).

## Lisensi

[MIT License](LICENSE).