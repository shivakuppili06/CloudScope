"""Local, bounded, per-workspace scan snapshots."""

import json
import sqlite3
from contextlib import closing
from datetime import timedelta

from . import demo
from .checks import summary


class History:
    def __init__(self, path, regions):
        self.path = path
        self.regions = regions

    def initialize(self, now, sandbox):
        self.path.parent.mkdir(exist_ok=True, parents=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS scans (
                id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT, totals TEXT, resources TEXT, scenario TEXT
            )""")
            if "scenario" not in {c[1] for c in db.execute("PRAGMA table_info(scans)")}:
                db.execute("ALTER TABLE scans ADD COLUMN scenario TEXT")
            if sandbox and not db.execute("SELECT 1 FROM scans LIMIT 1").fetchone():
                for age in reversed(range(30)):
                    self._insert(
                        db, now - timedelta(days=age), demo.scan(age), "baseline"
                    )

    def _insert(self, db, when, rows, scenario):
        totals = {
            region: summary([r for r in rows if r["region"] == region])
            for region in self.regions
        }
        db.execute(
            "INSERT INTO scans(timestamp, totals, resources, scenario) VALUES (?, ?, ?, ?)",
            (when.isoformat(), json.dumps(totals), json.dumps(rows), scenario),
        )

    def save(self, when, rows, scenario=None):
        with closing(sqlite3.connect(self.path)) as db, db:
            self._insert(db, when, rows, scenario)
            db.execute(
                "DELETE FROM scans WHERE id NOT IN (SELECT id FROM scans ORDER BY id DESC LIMIT 120)"
            )

    def read(self, selected=None):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("BEGIN")
            history = [
                {
                    "id": i,
                    "time": t,
                    "regions": json.loads(totals),
                    "scenario": scenario,
                }
                for i, t, totals, scenario in db.execute(
                    "SELECT id, timestamp, totals, scenario FROM scans ORDER BY id DESC"
                )
            ]
            if selected is None and history:
                selected = history[0]["id"]
            row = db.execute(
                "SELECT resources FROM scans WHERE id = ?", (selected,)
            ).fetchone()
            if selected is not None and not row:
                raise KeyError(selected)
            return {
                "selected": selected,
                "history": history,
                "rows": json.loads(row[0]) if row else [],
            }
