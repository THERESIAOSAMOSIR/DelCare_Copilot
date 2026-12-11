import csv
from pathlib import Path

from src.tools.knowledge_tool import OOD_THRESHOLD, _search

# (id, tipe, kueri, doc_id target atau None bila OOD)
QUERIES = [
    ("Q1", "literal", "Prosedur penanganan pasien gawat darurat henti napas dan henti jantung", "SOP-TRG-001"),
    ("Q2", "literal", "Kriteria dan alur rujukan pasien kritis menuju RSUD Porsea RS_A", "SOP-RUJ-005"),
    ("Q3", "awam", "Dada terasa sesak sekali, napas berbunyi mengi sehabis lari keliling lapangan", "SOP-MED-007"),
    ("Q4", "awam", "Patah tulang tangan membengkak dan sangat nyeri karena jatuh saat main basket", "SOP-MED-009"),
    ("Q5", "ood", "Bagaimana jadwal pembayaran cicilan uang kuliah tunggal di IT Del?", None),
    ("Q6", "ood", "Resep bumbu memasak arsik ikan mas khas tradisional Batak Toba", None),
    # TODO: tambah kueri baru (mis. pingsan/hipoglikemia -> SOP-MED-008, ambulans -> SOP-EVK-006, PDP -> POL-PDP-012)
]


def main():
    rows, hit1, hit3, rel, ood_ok, ood = [], 0, 0, 0, 0, 0
    for qid, tipe, q, target in QUERIES:
        res = _search(q, 5)
        ids = [r["doc_id"] for r in res]
        best = res[0]["score"] if res else 0.0
        if target:
            rel += 1
            h1, h3 = ids[:1] == [target], target in ids[:3]
            hit1 += h1
            hit3 += h3
            status = "TOP1" if h1 else ("TOP3" if h3 else "MISS")
        else:
            ood += 1
            ok_ = best < OOD_THRESHOLD
            ood_ok += ok_
            status = "DITOLAK" if ok_ else "LOLOS(SALAH)"
        rows.append([qid, tipe, q, target, ";".join(ids[:3]), best, status])
    out = Path(__file__).parent / "results" / "retrieval_m4.csv"
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "tipe", "kueri", "target", "top3", "skor_terbaik", "status"])
        w.writerows(rows)
    print(f"Top-1: {hit1}/{rel} | Top-3: {hit3}/{rel} | OOD ditolak: {ood_ok}/{ood} | threshold={OOD_THRESHOLD}")


if __name__ == "__main__":
    main()
