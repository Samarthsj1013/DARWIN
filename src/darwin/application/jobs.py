"""Single-API-process, explicitly authorized, bounded local research jobs.

SQLite records survive restarts. A running job is marked interrupted on restart;
multiple API workers must not share this database.
"""

import json
import multiprocessing
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from darwin.application.evidence import ROOT

LOCK = threading.Lock()
PROCESSES = {}
DB = ROOT / "artifacts" / "phase9" / "jobs.sqlite"


def now():
    return datetime.now(UTC).isoformat()


@contextmanager
def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize():
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS jobs (
          id TEXT PRIMARY KEY, config TEXT NOT NULL, state TEXT NOT NULL,
          created TEXT NOT NULL, started TEXT, finished TEXT, result TEXT, error TEXT)""")
        db.execute(
            "UPDATE jobs SET state='interrupted', finished=?, error=? "
            "WHERE state IN ('queued','running')",
            (now(), "Application restarted before completion"),
        )


def get(job_id):
    with connect() as db:
        row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if row is None:
        return None
    result = dict(row)
    result["config"] = json.loads(result["config"])
    return result


def list_jobs():
    with connect() as db:
        return [
            dict(row)
            for row in db.execute(
                "SELECT id,state,created,started,finished FROM jobs ORDER BY created DESC LIMIT 100"
            )
        ]


def start(config):
    with LOCK:
        with connect() as db:
            if db.execute("SELECT 1 FROM jobs WHERE state IN ('queued','running')").fetchone():
                raise RuntimeError("A replay is already in progress")
            job_id = uuid.uuid4().hex
            db.execute(
                "INSERT INTO jobs (id,config,state,created) VALUES (?,?,?,?)",
                (job_id, json.dumps(config), "queued", now()),
            )
        process = multiprocessing.get_context("spawn").Process(target=run, args=(job_id, config))
        try:
            process.start()
        except Exception:
            with connect() as db:
                db.execute(
                    "UPDATE jobs SET state='failed', finished=?, error=? WHERE id=?",
                    (now(), "Worker could not start", job_id),
                )
            raise
        PROCESSES[job_id] = process
        threading.Thread(target=watch, args=(job_id, process), daemon=True).start()
    return job_id


def watch(job_id, process):
    process.join()
    with LOCK:
        PROCESSES.pop(job_id, None)
        with connect() as db:
            db.execute(
                "UPDATE jobs SET state='failed', finished=?, error=? "
                "WHERE id=? AND state IN ('queued','running')",
                (now(), "Worker exited before recording a result", job_id),
            )


def cancel(job_id):
    with LOCK:
        process = PROCESSES.get(job_id)
        if not process or not process.is_alive():
            raise ValueError("Job is not running in this API process")
        process.terminate()
        process.join(timeout=10)
        if process.is_alive():
            raise RuntimeError("Worker did not stop")
        with connect() as db:
            updated = db.execute(
                "UPDATE jobs SET state='cancelled', finished=?, error=? "
                "WHERE id=? AND state IN ('queued','running')",
                (now(), "Stopped by authorized operator", job_id),
            )
            if updated.rowcount != 1:
                raise ValueError("Job already finished")


def run(job_id, config):
    try:
        with connect() as db:
            db.execute("UPDATE jobs SET state='running', started=? WHERE id=?", (now(), job_id))
        if config.get("kind") == "adaptation":
            from darwin.application.adaptation import execute

            path, _ = execute(config, ROOT / "artifacts" / "outputs")
        else:
            from darwin.phase3 import execute
            from darwin.scenarios import Scenario

            pattern, mechanism = {
                "stationary": ("stationary", "none"),
                "covariate": ("sudden", "covariate"),
                "concept": ("sudden", "concept"),
                "recurring": ("recurring", "concept"),
            }[config.get("scenario", "stationary")]
            scenario = Scenario(
                name="phase9-" + config.get("scenario", "stationary"),
                pattern=pattern,
                mechanism=mechanism,
                seed=config["seed"],
                evaluation_size=config["transactions"],
                onset=config["transactions"] // 2,
            )
            path, _ = execute(scenario, ROOT / "artifacts" / "outputs")
        with connect() as db:
            db.execute(
                "UPDATE jobs SET state='completed', finished=?, result=? WHERE id=?",
                (now(), Path(path).name, job_id),
            )
    except Exception:
        with connect() as db:
            db.execute(
                "UPDATE jobs SET state='failed', finished=?, error=? WHERE id=?",
                (now(), "Replay failed; inspect local experiment failure artifact", job_id),
            )
