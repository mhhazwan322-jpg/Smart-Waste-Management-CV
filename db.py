import sqlite3
from contextlib import closing

SCHEMA = """
CREATE TABLE IF NOT EXISTS scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL DEFAULT (datetime('now')),
    category TEXT NOT NULL,
    label TEXT,
    confidence REAL,
    source TEXT NOT NULL DEFAULT 'camera',
    corrected INTEGER NOT NULL DEFAULT 0
);
"""

RECYCLABLE = ("paper", "can", "plastic", "glass")


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(path):
    with closing(connect(path)) as conn:
        conn.executescript(SCHEMA)
        conn.commit()


def add_scan(path, category, label=None, confidence=None, source="camera", corrected=False):
    with closing(connect(path)) as conn:
        cur = conn.execute(
            "INSERT INTO scans (category, label, confidence, source, corrected) VALUES (?,?,?,?,?)",
            (category, label, confidence, source, int(bool(corrected))),
        )
        conn.commit()
        return cur.lastrowid


def recent_scans(path, limit=20):
    with closing(connect(path)) as conn:
        rows = conn.execute(
            "SELECT id, ts, category, label, confidence, source, corrected "
            "FROM scans ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def stats(path):
    with closing(connect(path)) as conn:
        by_cat = {
            r["category"]: r["n"]
            for r in conn.execute("SELECT category, COUNT(*) AS n FROM scans GROUP BY category")
        }
        daily = [
            dict(r)
            for r in conn.execute(
                "SELECT date(ts) AS day, COUNT(*) AS n FROM scans "
                "GROUP BY date(ts) ORDER BY day DESC LIMIT 7"
            )
        ]
        corrected = conn.execute("SELECT COUNT(*) FROM scans WHERE corrected=1").fetchone()[0]
    total = sum(by_cat.values())
    recyclable = sum(by_cat.get(c, 0) for c in RECYCLABLE)
    compost = by_cat.get("organic", 0)
    return {
        "total": total,
        "by_category": by_cat,
        "recyclable": recyclable,
        "compostable": compost,
        "landfill": by_cat.get("general", 0),
        "diversion_rate": round((recyclable + compost) / total * 100, 1) if total else 0.0,
        "corrected": corrected,
        "daily": list(reversed(daily)),
    }


def clear(path):
    with closing(connect(path)) as conn:
        conn.execute("DELETE FROM scans")
        conn.commit()
