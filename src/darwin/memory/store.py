"""Local append-only, as-of-time research experience storage."""

import json
import sqlite3
from pathlib import Path

from darwin.adaptation.contracts import timestamp


def _time(value):
    return timestamp(value).isoformat(timespec="nanoseconds")


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


class MemoryStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS experiences (
            id TEXT PRIMARY KEY, stream TEXT NOT NULL, created TEXT NOT NULL,
            ingested TEXT NOT NULL, decision TEXT NOT NULL, fingerprint TEXT NOT NULL,
            metadata TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS outcomes (
            id TEXT PRIMARY KEY, experience_id TEXT NOT NULL REFERENCES experiences(id),
            kind TEXT NOT NULL CHECK(kind IN ('comparison','retrospective','failure')),
            available TEXT NOT NULL, ingested TEXT NOT NULL, payload TEXT NOT NULL
        );
        CREATE TRIGGER IF NOT EXISTS no_experience_update BEFORE UPDATE ON experiences BEGIN
            SELECT RAISE(ABORT,'append-only');
        END;
        CREATE TRIGGER IF NOT EXISTS no_experience_delete BEFORE DELETE ON experiences BEGIN
            SELECT RAISE(ABORT,'append-only');
        END;
        CREATE TRIGGER IF NOT EXISTS no_outcome_update BEFORE UPDATE ON outcomes BEGIN
            SELECT RAISE(ABORT,'append-only');
        END;
        CREATE TRIGGER IF NOT EXISTS no_outcome_delete BEFORE DELETE ON outcomes BEGIN
            SELECT RAISE(ABORT,'append-only');
        END;
        """)
        self.db.commit()

    def close(self):
        self.db.close()

    def add_experience(
        self, identifier, stream, created, ingested, decision, fingerprint, metadata
    ):
        created, ingested, decision = map(_time, (created, ingested, decision))
        if not identifier or not stream or created > ingested or decision > created:
            raise ValueError("invalid experience identity or chronology")
        if _time(fingerprint["cutoff"]) > decision:
            raise ValueError("fingerprint cutoff follows decision")
        with self.db:
            self.db.execute(
                "INSERT INTO experiences VALUES (?,?,?,?,?,?,?)",
                (
                    identifier,
                    stream,
                    created,
                    ingested,
                    decision,
                    _json(fingerprint),
                    _json(metadata),
                ),
            )

    def add_outcome(self, identifier, experience_id, kind, available, ingested, payload):
        available, ingested = map(_time, (available, ingested))
        row = self.db.execute(
            "SELECT created FROM experiences WHERE id=?", (experience_id,)
        ).fetchone()
        if not row or available < row[0] or ingested < available:
            raise ValueError("invalid outcome chronology")
        with self.db:
            self.db.execute(
                "INSERT INTO outcomes VALUES (?,?,?,?,?,?)",
                (identifier, experience_id, kind, available, ingested, _json(payload)),
            )

    def as_of(self, stream, decision):
        decision = _time(decision)
        rows = self.db.execute(
            "SELECT id,decision,fingerprint,metadata FROM experiences "
            "WHERE stream=? AND created<? AND ingested<? ORDER BY id",
            (stream, decision, decision),
        ).fetchall()
        result = []
        for identifier, at, fp, metadata in rows:
            outcomes = self.db.execute(
                "SELECT id,kind,available,ingested,payload FROM outcomes "
                "WHERE experience_id=? AND available<? AND ingested<? "
                "ORDER BY available,ingested,id",
                (identifier, decision, decision),
            ).fetchall()
            result.append(
                {
                    "id": identifier,
                    "decision": at,
                    "fingerprint": json.loads(fp),
                    "metadata": json.loads(metadata),
                    "outcomes": [
                        {
                            "id": o[0],
                            "kind": o[1],
                            "available": o[2],
                            "ingested": o[3],
                            "payload": json.loads(o[4]),
                        }
                        for o in outcomes
                    ],
                }
            )
        return result
