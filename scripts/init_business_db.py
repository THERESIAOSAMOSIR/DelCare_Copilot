
import sqlite3
from datetime import datetime
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "data" / "business.db"

# Jadwal dari keluaran nyata solver M2 (cuti D1:Jumat, N2:Rabu).
# TODO (opsional): ganti dengan pemanggilan src.csp.solver agar dinamis.
ROSTER = [
    ("Senin", "Pagi", "D1", "N2", "N6"), ("Senin", "Sore", "D2", "N1", "N3"),
    ("Selasa", "Pagi", "D1", "N2", "N4"), ("Selasa", "Sore", "D3", "N5", "N6"),
    ("Rabu", "Pagi", "D1", "N1", "N3"), ("Rabu", "Sore", "D2", "N4", "N5"),
    ("Kamis", "Pagi", "D3", "N1", "N2"), ("Kamis", "Sore", "D1", "N3", "N4"),
    ("Jumat", "Pagi", "D2", "N5", "N6"), ("Jumat", "Sore", "D3", "N1", "N2"),
]
HOSPITALS = [("RS_A", "TERSEDIA", 12), ("RS_B", "TERBATAS", 3), ("RS_C", "PENUH", 0)]  # sintetis

DB.parent.mkdir(exist_ok=True)
DB.unlink(missing_ok=True)
con = sqlite3.connect(DB)
con.executescript("""
CREATE TABLE hospitals(name TEXT PRIMARY KEY, status TEXT, capacity INTEGER, updated_at TEXT);
CREATE TABLE duty_roster(day TEXT, shift TEXT, doctor TEXT, nurse1 TEXT, nurse2 TEXT,
                         PRIMARY KEY(day, shift));
""")
now = datetime.now().isoformat(timespec="seconds")
con.executemany("INSERT INTO hospitals VALUES(?,?,?,?)", [(n, s, c, now) for n, s, c in HOSPITALS])
con.executemany("INSERT INTO duty_roster VALUES(?,?,?,?,?)", ROSTER)
con.commit()
print("business.db dibuat:", DB)
