"""SQLite registry and explicitly authorized deployment simulation.

The caller and local filesystem are trusted. This is not an authentication service.
"""

import hashlib
import json
import sqlite3
import uuid
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _now():
    return datetime.now(UTC).isoformat()


class Registry:
    def __init__(self, database, artifact_root):
        self.root = Path(artifact_root).resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("artifact root must be a directory")
        self.db = sqlite3.connect(database, timeout=10, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        existing = {
            row[0]
            for row in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")
            if not row[0].startswith("sqlite_")
        }
        expected = {"models", "states", "validations", "requests", "pointer", "audit"}
        if existing and not expected.issubset(existing):
            self.db.close()
            raise ValueError("database is not an isolated DARWIN simulation registry")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS models (
          id TEXT PRIMARY KEY, parent TEXT REFERENCES models(id), artifact TEXT NOT NULL,
          sha256 TEXT NOT NULL, metadata TEXT NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS states (model TEXT PRIMARY KEY REFERENCES models(id),
          state TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS validations (id TEXT PRIMARY KEY, model TEXT NOT NULL
          REFERENCES models(id), evidence TEXT NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS requests (id TEXT PRIMARY KEY, action TEXT NOT NULL,
          target TEXT NOT NULL REFERENCES models(id), expected TEXT, operator TEXT NOT NULL,
          reason TEXT NOT NULL, evidence TEXT NOT NULL, decision TEXT NOT NULL,
          created TEXT NOT NULL, decided TEXT, executed TEXT);
        CREATE TABLE IF NOT EXISTS pointer (singleton INTEGER PRIMARY KEY CHECK(singleton=1),
          active TEXT REFERENCES models(id));
        INSERT OR IGNORE INTO pointer(singleton,active) VALUES (1,NULL);
        CREATE TABLE IF NOT EXISTS audit (seq INTEGER PRIMARY KEY AUTOINCREMENT,
          at TEXT NOT NULL, event TEXT NOT NULL, detail TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS models_no_update BEFORE UPDATE ON models BEGIN
          SELECT RAISE(ABORT,'immutable model'); END;
        CREATE TRIGGER IF NOT EXISTS models_no_delete BEFORE DELETE ON models BEGIN
          SELECT RAISE(ABORT,'immutable model'); END;
        CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit BEGIN
          SELECT RAISE(ABORT,'append-only audit'); END;
        CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit BEGIN
          SELECT RAISE(ABORT,'append-only audit'); END;
        CREATE TRIGGER IF NOT EXISTS validations_no_update BEFORE UPDATE ON validations BEGIN
          SELECT RAISE(ABORT,'immutable validation'); END;
        CREATE TRIGGER IF NOT EXISTS validations_no_delete BEFORE DELETE ON validations BEGIN
          SELECT RAISE(ABORT,'immutable validation'); END;
        """)
        pointer_columns = {row[1] for row in self.db.execute("PRAGMA table_info(pointer)")}
        if "generation" not in pointer_columns:
            self.db.execute("ALTER TABLE pointer ADD COLUMN generation INTEGER NOT NULL DEFAULT 0")
        request_columns = {row[1] for row in self.db.execute("PRAGMA table_info(requests)")}
        if "expected_generation" not in request_columns:
            self.db.execute("ALTER TABLE requests ADD COLUMN expected_generation INTEGER")

    def close(self):
        self.db.close()

    def _audit(self, event, detail):
        self.db.execute(
            "INSERT INTO audit(at,event,detail) VALUES (?,?,?)", (_now(), event, _json(detail))
        )

    def _path(self, path):
        p = Path(path).resolve(strict=True)
        if not p.is_file() or not p.is_relative_to(self.root):
            raise ValueError("artifact must be a file inside the trusted root")
        return p

    def register(self, model_id, path, metadata, parent=None):
        required = (
            "family",
            "feature_schema",
            "preprocessing",
            "calibration",
            "threshold",
            "training_cutoff",
        )
        if not model_id or any(k not in metadata or metadata[k] is None for k in required):
            raise ValueError("missing model identity or compatibility metadata")
        if (
            not isinstance(metadata["threshold"], (int, float))
            or not 0 <= metadata["threshold"] <= 1
        ):
            raise ValueError("invalid threshold")
        path = self._path(path)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if metadata.get("artifact_sha256", digest) != digest:
            raise ValueError("artifact checksum mismatch")
        if parent == model_id:
            raise ValueError("cyclic lineage")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self.db.execute(
                "INSERT INTO models VALUES (?,?,?,?,?,?)",
                (
                    model_id,
                    parent,
                    str(path),
                    digest,
                    _json({**metadata, "schema_version": 1}),
                    _now(),
                ),
            )
            self.db.execute("INSERT INTO states VALUES (?,?)", (model_id, "candidate"))
            self._audit("registration", {"model": model_id, "parent": parent})
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        return model_id

    def model(self, identifier):
        row = self.db.execute(
            "SELECT m.*,s.state FROM models m JOIN states s ON m.id=s.model WHERE m.id=?",
            (identifier,),
        ).fetchone()
        if row is None:
            raise ValueError("unknown model")
        result = dict(row)
        result["metadata"] = json.loads(result["metadata"])
        return result

    def verify(self, identifier):
        model = self.model(identifier)
        try:
            valid = (
                hashlib.sha256(self._path(model["artifact"]).read_bytes()).hexdigest()
                == model["sha256"]
            )
        except (OSError, ValueError):
            valid = False
        if not valid:
            self._audit("artifact_verification_failed", {"model": identifier})
        return valid

    def load_trusted(self, identifier, *, trust=False):
        """Deserialize only explicitly trusted bytes after verifying the registered digest."""
        if not trust:
            raise ValueError("trusted local artifact authorization required")
        import joblib

        model = self.model(identifier)
        data = self._path(model["artifact"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != model["sha256"]:
            self._audit("artifact_verification_failed", {"model": identifier})
            raise ValueError("artifact checksum mismatch")
        return joblib.load(BytesIO(data))

    def lineage(self, identifier):
        result = []
        while identifier is not None:
            model = self.model(identifier)
            result.append(model)
            identifier = model["parent"]
        return result

    def transition(self, identifier, state, operator, reason):
        """Archive or quarantine inactive versions; neither can be silently restored."""
        if not operator.strip() or not reason.strip() or state not in ("archived", "quarantined"):
            raise ValueError("explicit operator, reason and valid transition required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            model = self.model(identifier)
            if model["state"] not in ("candidate", "validated", "rejected", "superseded"):
                raise ValueError("invalid lifecycle transition")
            self.db.execute("UPDATE states SET state=? WHERE model=?", (state, identifier))
            self._audit(state, {"model": identifier, "operator": operator, "reason": reason})
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            self._audit(
                "transition_failed", {"model": identifier, "state": state, "reason": str(exc)}
            )
            raise

    def validate(self, identifier, evidence):
        # These are explicit research assertions; provenance is not authenticated.
        for key in (
            "independent",
            "passed",
            "n",
            "positive",
            "negative",
            "data_quality",
            "metrics",
            "resources",
            "validation_start",
            "validation_end",
            "comparison_ids_sha256",
        ):
            if key not in evidence:
                raise ValueError("incomplete validation evidence")
        try:
            cutoff = datetime.fromisoformat(self.model(identifier)["metadata"]["training_cutoff"])
            start = datetime.fromisoformat(evidence["validation_start"])
            end = datetime.fromisoformat(evidence["validation_end"])
            if (
                not cutoff.tzinfo
                or not start.tzinfo
                or not end.tzinfo
                or not cutoff <= start < end
                or not evidence["comparison_ids_sha256"]
            ):
                raise ValueError("validation must follow the training cutoff")
        except (TypeError, KeyError) as exc:
            raise ValueError("invalid validation chronology") from exc
        validation_id = uuid.uuid4().hex
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                if self.model(identifier)["state"] != "candidate":
                    raise ValueError("invalid validation transition")
                self.db.execute(
                    "INSERT INTO validations VALUES (?,?,?,?)",
                    (validation_id, identifier, _json(evidence), _now()),
                )
                state = (
                    "validated"
                    if evidence["independent"] is True and evidence["passed"] is True
                    else "rejected"
                )
                self.db.execute(
                    "UPDATE states SET state=? WHERE model=? AND state='candidate'",
                    (state, identifier),
                )
                self._audit(
                    "validation", {"model": identifier, "validation": validation_id, "state": state}
                )
                self.db.commit()
            except Exception as exc:
                self.db.rollback()
                self._audit("validation_failed", {"model": identifier, "reason": str(exc)})
                raise
        return validation_id

    def active(self):
        return self.db.execute("SELECT active FROM pointer WHERE singleton=1").fetchone()[0]

    def generation(self):
        return self.db.execute("SELECT generation FROM pointer WHERE singleton=1").fetchone()[0]

    def eligibility(self, identifier, policy):
        if any(
            not isinstance(policy.get("min_" + k, 1), int) or policy.get("min_" + k, 1) < 1
            for k in ("n", "positive", "negative")
        ):
            raise ValueError("evidence minimums must be positive integers")
        model = self.model(identifier)
        reasons = []
        if model["state"] not in ("validated", "superseded"):
            reasons.append("invalid lifecycle state")
        if not self.verify(identifier):
            reasons.append("artifact missing or corrupt")
        active = self.active()
        if active:
            reference = self.model(active)["metadata"]
            for key in ("feature_schema", "preprocessing", "calibration"):
                if model["metadata"][key] != reference[key]:
                    reasons.append("incompatible " + key)
            if identifier == active:
                reasons.append("model already active")
        else:
            for key in ("feature_schema", "preprocessing", "calibration"):
                if "expected_" + key not in policy:
                    reasons.append("missing simulation " + key)
                elif model["metadata"][key] != policy["expected_" + key]:
                    reasons.append("incompatible " + key)
        row = self.db.execute(
            "SELECT evidence FROM validations WHERE model=? ORDER BY rowid DESC LIMIT 1",
            (identifier,),
        ).fetchone()
        if row is None:
            reasons.append("independent validation missing")
        else:
            e = json.loads(row[0])
            if (
                e.get("independent") is not True
                or e.get("passed") is not True
                or e.get("data_quality") is not True
            ):
                reasons.append("validation or data quality failed")
            for k in ("n", "positive", "negative"):
                if not isinstance(e.get(k), int) or e[k] < policy.get("min_" + k, 1):
                    reasons.append("insufficient " + k)
            if all(isinstance(e.get(k), int) for k in ("n", "positive", "negative")) and (
                e["positive"] + e["negative"] != e["n"]
            ):
                reasons.append("inconsistent class counts")
            for k, limit in policy.get("min_metrics", {}).items():
                if e.get("metrics", {}).get(k) is None or e["metrics"][k] < limit:
                    reasons.append("metric constraint: " + k)
            for k, limit in policy.get("max_resources", {}).items():
                if e.get("resources", {}).get(k) is None or e["resources"][k] > limit:
                    reasons.append("resource constraint: " + k)
        assessment = {
            "eligible": not reasons,
            "reasons": reasons,
            "model": identifier,
            "active": active,
        }
        self._audit("eligibility_assessed", assessment)
        return assessment

    def request(self, action, target, operator, reason, policy):
        if action not in ("promote", "rollback") or not operator.strip() or not reason.strip():
            self._audit(
                "approval_request_failed",
                {
                    "target": target,
                    "action": action,
                    "reason": "missing authorization or invalid action",
                },
            )
            raise ValueError("explicit operator, reason and valid action required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            assessment = self.eligibility(target, policy)
            if action == "rollback" and self.model(target)["state"] != "superseded":
                assessment["reasons"].append("rollback target was not previously active")
                assessment["eligible"] = False
            rid = uuid.uuid4().hex
            self.db.execute(
                "INSERT INTO requests VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    rid,
                    action,
                    target,
                    self.active(),
                    operator,
                    reason,
                    _json({"policy": policy, "assessment": assessment}),
                    "pending",
                    _now(),
                    None,
                    None,
                    self.generation(),
                ),
            )
            self._audit("approval_requested", {"request": rid, "assessment": assessment})
            self.db.commit()
            return rid
        except Exception as exc:
            self.db.rollback()
            self._audit(
                "approval_request_failed", {"target": target, "action": action, "reason": str(exc)}
            )
            raise

    def decide(self, rid, operator, approve):
        if not operator.strip() or not isinstance(approve, bool):
            raise ValueError("operator assertion and decision required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = self.db.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
            if not row or row["decision"] != "pending":
                raise ValueError("unknown or already decided request")
            assessment = self.eligibility(row["target"], json.loads(row["evidence"])["policy"])
            if approve and (
                not assessment["eligible"]
                or self.active() != row["expected"]
                or self.generation() != row["expected_generation"]
            ):
                raise ValueError("ineligible or stale request")
            decision = "approved" if approve else "rejected"
            self.db.execute(
                "UPDATE requests SET decision=?,decided=? WHERE id=?", (decision, _now(), rid)
            )
            self._audit(
                "approval_decision", {"request": rid, "decision": decision, "operator": operator}
            )
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            self._audit("approval_failed", {"request": rid, "reason": str(exc)})
            raise

    def execute(self, rid, operator):
        if not operator.strip():
            raise ValueError("operator assertion required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = self.db.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
            if not row or row["decision"] != "approved" or row["executed"]:
                raise ValueError("request not approved or already executed")
            if self.active() != row["expected"] or self.generation() != row["expected_generation"]:
                raise ValueError("stale approval")
            assessment = self.eligibility(row["target"], json.loads(row["evidence"])["policy"])
            if not assessment["eligible"]:
                raise ValueError("ineligible target: " + ", ".join(assessment["reasons"]))
            if row["action"] == "rollback" and self.model(row["target"])["state"] != "superseded":
                raise ValueError("invalid rollback target")
            if row["expected"]:
                self.db.execute(
                    "UPDATE states SET state='superseded' WHERE model=?", (row["expected"],)
                )
            self.db.execute("UPDATE states SET state='active' WHERE model=?", (row["target"],))
            self.db.execute(
                "UPDATE pointer SET active=?,generation=generation+1 WHERE singleton=1",
                (row["target"],),
            )
            self.db.execute("UPDATE requests SET executed=? WHERE id=?", (_now(), rid))
            self._audit(
                row["action"],
                {
                    "request": rid,
                    "previous": row["expected"],
                    "active": row["target"],
                    "operator": operator,
                },
            )
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            self._audit("execution_failed", {"request": rid, "reason": str(exc)})
            raise
