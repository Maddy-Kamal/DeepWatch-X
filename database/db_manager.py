# =============================================================
# DeepWatch-Pro / DeepWatch X — database/db_manager.py
# SQLite persistence layer — single source of truth for all data
# =============================================================

import sqlite3
import os
import sys
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

VALID_ALERT_TYPES = {"LOITERING", "RUNNING", "CROWD", "INTRUSION"}


class DatabaseManager:
    def __init__(self):
        self.db_path            = config.DATABASE_PATH
        self.current_session_id = None
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._create_tables()
        print(f"[DB] Ready -> {self.db_path}")

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _create_tables(self):
        ddl = [
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id                  INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at          TEXT    NOT NULL,
                ended_at            TEXT,
                total_alerts_logged INTEGER NOT NULL DEFAULT 0,
                notes               TEXT
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS alerts (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                timestamp  TEXT    NOT NULL,
                alert_type TEXT    NOT NULL,
                track_id   INTEGER,
                message    TEXT    NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS occupancy_log (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id   INTEGER NOT NULL,
                timestamp    TEXT    NOT NULL,
                person_count INTEGER NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(id)
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_alerts_session ON alerts(session_id)",
            "CREATE INDEX IF NOT EXISTS idx_alerts_type    ON alerts(alert_type)",
            "CREATE INDEX IF NOT EXISTS idx_occ_session    ON occupancy_log(session_id)",
        ]
        conn = self._get_connection()
        try:
            for stmt in ddl:
                conn.execute(stmt)
            conn.commit()
        finally:
            conn.close()

    def start_session(self, notes=None):
        started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = self._get_connection()
        try:
            cur = conn.execute(
                "INSERT INTO sessions (started_at, notes) VALUES (?, ?)",
                (started_at, notes),
            )
            conn.commit()
            self.current_session_id = cur.lastrowid
        finally:
            conn.close()
        print(f"[DB] Session #{self.current_session_id} started at {started_at}")
        return self.current_session_id

    def end_session(self):
        if not self.current_session_id:
            return
        ended_at     = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        total_alerts = self.get_alert_count(session_id=self.current_session_id)
        conn = self._get_connection()
        try:
            conn.execute(
                "UPDATE sessions SET ended_at = ?, total_alerts_logged = ? WHERE id = ?",
                (ended_at, total_alerts, self.current_session_id),
            )
            conn.commit()
        finally:
            conn.close()
        print(f"[DB] Session #{self.current_session_id} ended ({total_alerts} alerts logged)")
        self.current_session_id = None

    def log_alert(self, alert_type, track_id, message):
        if not self.current_session_id:
            print("[DB WARNING] log_alert() called before start_session() — skipped")
            return None
        alert_type = str(alert_type).strip().upper()
        if alert_type not in VALID_ALERT_TYPES:
            print(f"[DB WARNING] log_alert() rejected invalid alert_type: {alert_type!r}")
            return None
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = self._get_connection()
        try:
            cur = conn.execute(
                """
                INSERT INTO alerts (session_id, timestamp, alert_type, track_id, message)
                VALUES (?, ?, ?, ?, ?)
                """,
                (self.current_session_id, timestamp, alert_type, track_id, message),
            )
            conn.commit()
            alert_id = cur.lastrowid
        finally:
            conn.close()
        print(f"[DB] Alert #{alert_id} -> {alert_type} | {message}")
        return alert_id

    def log_occupancy(self, person_count):
        if not self.current_session_id:
            return None
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = self._get_connection()
        try:
            cur = conn.execute(
                "INSERT INTO occupancy_log (session_id, timestamp, person_count) VALUES (?, ?, ?)",
                (self.current_session_id, timestamp, person_count),
            )
            conn.commit()
            row_id = cur.lastrowid
        finally:
            conn.close()
        return row_id

    def get_occupancy_trend(self, session_id=None, limit=200):
        conn = self._get_connection()
        try:
            if session_id is not None:
                cur = conn.execute(
                    """
                    SELECT timestamp, person_count FROM occupancy_log
                    WHERE session_id = ? ORDER BY id ASC LIMIT ?
                    """,
                    (session_id, limit),
                )
            else:
                cur = conn.execute(
                    """
                    SELECT timestamp, person_count FROM (
                        SELECT timestamp, person_count, id FROM occupancy_log
                        ORDER BY id DESC LIMIT ?
                    ) sub ORDER BY id ASC
                    """,
                    (limit,),
                )
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    def get_recent_alerts(self, limit=50):
        conn = self._get_connection()
        try:
            cur = conn.execute(
                """
                SELECT id, session_id, timestamp, alert_type, track_id, message
                FROM alerts ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            )
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    def get_alerts_by_session(self, session_id, limit=200):
        conn = self._get_connection()
        try:
            cur = conn.execute(
                """
                SELECT id, session_id, timestamp, alert_type, track_id, message
                FROM alerts WHERE session_id = ? ORDER BY id DESC LIMIT ?
                """,
                (session_id, limit),
            )
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    def get_alert_count(self, session_id=None):
        conn = self._get_connection()
        try:
            if session_id is not None:
                cur = conn.execute(
                    "SELECT COUNT(*) FROM alerts WHERE session_id = ?", (session_id,)
                )
            else:
                cur = conn.execute("SELECT COUNT(*) FROM alerts")
            return cur.fetchone()[0]
        finally:
            conn.close()

    def get_alert_summary(self):
        conn = self._get_connection()
        try:
            cur = conn.execute(
                """
                SELECT alert_type, COUNT(*) AS count FROM alerts
                GROUP BY alert_type ORDER BY count DESC
                """,
            )
            return {r["alert_type"]: r["count"] for r in cur.fetchall()}
        finally:
            conn.close()

    def get_all_sessions(self):
        conn = self._get_connection()
        try:
            cur = conn.execute(
                """
                SELECT id, started_at, ended_at, total_alerts_logged, notes
                FROM sessions ORDER BY id DESC
                """,
            )
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    def get_session_stats(self, session_id):
        conn = self._get_connection()
        try:
            cur = conn.execute(
                """
                SELECT alert_type, COUNT(*) AS count FROM alerts
                WHERE session_id = ? GROUP BY alert_type
                """,
                (session_id,),
            )
            alert_summary = {r["alert_type"]: r["count"] for r in cur.fetchall()}
            cur = conn.execute(
                """
                SELECT MAX(person_count) AS peak, AVG(person_count) AS avg
                FROM occupancy_log WHERE session_id = ?
                """,
                (session_id,),
            )
            row = cur.fetchone()
            peak_occ = int(row["peak"] or 0)
            avg_occ  = round(float(row["avg"] or 0), 1)
        finally:
            conn.close()
        return {
            "alert_summary":   alert_summary,
            "peak_occupancy":  peak_occ,
            "avg_occupancy":   avg_occ,
            "total_alerts":    sum(alert_summary.values()),
        }


if __name__ == "__main__":
    import tempfile

    original_path        = config.DATABASE_PATH
    config.DATABASE_PATH = os.path.join(tempfile.gettempdir(), "deepwatch_test.db")

    print("=" * 55)
    print("  DeepWatch Database — Self-Test")
    print("=" * 55)

    db = DatabaseManager()
    sid = db.start_session(notes="Self-test run")
    assert db.current_session_id == sid, "session_id mismatch"

    db.log_alert("LOITERING", track_id=1,    message="ID:1 loitering 8s")
    db.log_alert("RUNNING",   track_id=2,    message="ID:2 running 95px/s")
    db.log_alert("CROWD",     track_id=None, message="Crowd: 5 persons")
    db.log_alert("INTRUSION", track_id=3,    message="ID:3 restricted zone")
    db.log_alert("INVALID",   track_id=1,    message="should be skipped")

    for count in [1, 2, 3, 2, 1]:
        db.log_occupancy(count)

    db.end_session()
    assert db.current_session_id is None, "session_id should be None after end"

    alerts = db.get_recent_alerts(limit=10)
    assert len(alerts) == 4, f"expected 4 alerts, got {len(alerts)}"

    by_session = db.get_alerts_by_session(sid, limit=10)
    assert len(by_session) == 4, f"expected 4 session-scoped alerts, got {len(by_session)}"

    summary = db.get_alert_summary()
    assert summary.get("LOITERING") == 1
    assert summary.get("INTRUSION") == 1
    assert "INVALID" not in summary, "INVALID type should have been rejected"

    sessions = db.get_all_sessions()
    assert len(sessions) == 1

    occ = db.get_occupancy_trend(limit=100)
    assert len(occ) == 5, f"expected 5 occupancy rows, got {len(occ)}"

    stats = db.get_session_stats(sid)
    assert stats["peak_occupancy"] == 3
    assert stats["total_alerts"]   == 4

    print("\n  All assertions passed.")
    print(f"  Alerts logged : {db.get_alert_count()}")
    print(f"  Sessions total: {len(db.get_all_sessions())}")
    print("=" * 55)

    config.DATABASE_PATH = original_path
    os.remove(db.db_path)
