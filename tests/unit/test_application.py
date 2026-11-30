from fastapi.testclient import TestClient

from darwin.application.api import app


def test_health_and_unsupported_write():
    client = TestClient(app)
    assert client.get("/api/v1/health").json()["status"] == "ok"
    assert client.post("/api/v1/overview").status_code == 405


def test_pagination_bounds():
    client = TestClient(app)
    assert client.get("/api/v1/decisions?limit=101").status_code == 422
    assert client.get("/api/v1/decisions?offset=-1").status_code == 422


def test_missing_evidence_hides_path(monkeypatch):
    from darwin.application import evidence

    def missing():
        raise FileNotFoundError("private path")

    monkeypatch.setattr(evidence, "reference", missing)
    response = TestClient(app).get("/api/v1/overview")
    assert response.status_code == 503
    assert "private path" not in response.text


def test_replay_requires_authorization_and_bounds():
    client = TestClient(app)
    assert client.post("/api/v1/replays", json={"authorized": False}).status_code == 403
    assert (
        client.post("/api/v1/replays", json={"authorized": True, "transactions": 2001}).status_code
        == 422
    )


def test_adaptation_and_simulated_transition_require_authorization():
    client = TestClient(app)
    response = client.post(
        "/api/v1/adaptations",
        json={"operator": "researcher", "reason": "test", "authorized": False},
    )
    assert response.status_code == 403
    response = client.post(
        "/api/v1/registry/simulation/requests",
        json={
            "operator": "researcher",
            "authorized": False,
            "action": "promote",
            "target": "a" * 32,
            "reason": "test",
        },
    )
    assert response.status_code == 403


def test_interrupted_job_recovery_and_completed_persistence(tmp_path, monkeypatch):
    from darwin.application import jobs

    monkeypatch.setattr(jobs, "DB", tmp_path / "jobs.sqlite")
    jobs.initialize()
    with jobs.connect() as db:
        db.execute(
            "INSERT INTO jobs (id,config,state,created) VALUES (?,?,?,?)",
            ("unfinished", "{}", "running", "2020-01-01"),
        )
        db.execute(
            "INSERT INTO jobs (id,config,state,created,result) VALUES (?,?,?,?,?)",
            ("finished", "{}", "completed", "2020-01-01", "phase3-" + "a" * 32),
        )
    jobs.initialize()
    assert jobs.get("unfinished")["state"] == "interrupted"
    assert jobs.get("finished")["state"] == "completed"


def test_monitoring_does_not_expose_future_label_status(tmp_path, monkeypatch):
    import json

    from darwin.application import evidence, jobs

    monkeypatch.setattr(jobs, "DB", tmp_path / "jobs.sqlite")
    monkeypatch.setattr(evidence, "OUTPUT", tmp_path)
    jobs.initialize()
    run = "phase3-" + "a" * 32
    (tmp_path / run).mkdir()
    (tmp_path / run / "summary.json").write_text(
        json.dumps({"observed": 1, "pending": 1, "permanently_missing": 1}), encoding="utf-8"
    )
    with jobs.connect() as db:
        db.execute(
            "INSERT INTO jobs (id,config,state,created,result) VALUES (?,?,?,?,?)",
            ("finished", "{}", "completed", "2020-01-01", run),
        )
    response = TestClient(app).get("/api/v1/jobs/finished/monitoring")
    assert response.status_code == 200
    assert "pending" not in response.json()
    assert "permanently_missing" not in response.json()


def test_catalog_reports_missing_and_corrupted_artifacts(tmp_path, monkeypatch):
    from darwin.application import evidence

    monkeypatch.setattr(evidence, "OUTPUT", tmp_path)
    run = tmp_path / evidence.BASELINE_ID
    run.mkdir()
    (run / "report.json").write_text("not JSON", encoding="utf-8")
    items = evidence.experiment_catalog()
    assert items[0]["validation"] == "invalid or unreadable"
    assert items[1]["available"] is False


def test_job_result_path_cannot_escape_output_root(tmp_path, monkeypatch):
    from darwin.application import jobs

    monkeypatch.setattr(jobs, "DB", tmp_path / "jobs.sqlite")
    jobs.initialize()
    with jobs.connect() as db:
        db.execute(
            "INSERT INTO jobs (id,config,state,created,result) VALUES (?,?,?,?,?)",
            ("bad", "{}", "completed", "2020-01-01", "../../secret"),
        )
    assert TestClient(app).get("/api/v1/jobs/bad/monitoring").status_code == 409


def test_prediction_pagination_excludes_labels(tmp_path, monkeypatch):
    from darwin.application import evidence, jobs

    monkeypatch.setattr(jobs, "DB", tmp_path / "jobs.sqlite")
    monkeypatch.setattr(evidence, "OUTPUT", tmp_path)
    jobs.initialize()
    run = "phase3-" + "b" * 32
    (tmp_path / run).mkdir()
    (tmp_path / run / "predictions.csv").write_text(
        "transaction_id,event_time,prediction_time,model_id,model_version,probability,"
        "threshold,predicted_class,latency_seconds,fraud\n"
        "t1,1,1,m,1,0.4,0.5,0,0.1,1\n"
        "t2,2,2,m,1,0.6,0.5,1,0.1,0\n",
        encoding="utf-8",
    )
    with jobs.connect() as db:
        db.execute(
            "INSERT INTO jobs (id,config,state,created,result) VALUES (?,?,?,?,?)",
            ("done", "{}", "completed", "2020-01-01", run),
        )
    client = TestClient(app)
    result = client.get("/api/v1/jobs/done/predictions?offset=1&limit=1").json()
    assert result["total"] == 2
    assert result["items"][0]["transaction_id"] == "t2"
    assert "fraud" not in result["items"][0]
    assert client.get("/api/v1/jobs/done/predictions?limit=101").status_code == 422


def test_memory_api_excludes_outcomes_after_cutoff(tmp_path, monkeypatch):
    from darwin.application import memory
    from darwin.memory.store import MemoryStore

    path = tmp_path / "memory.sqlite"
    store = MemoryStore(path)
    store.add_experience(
        "experience",
        "stream",
        "2020-01-02T00:00:00Z",
        "2020-01-02T00:00:00Z",
        "2020-01-02T00:00:00Z",
        {"cutoff": "2020-01-01T00:00:00Z"},
        {"strategy": "none", "candidate_artifact": "private path"},
    )
    store.add_outcome(
        "later",
        "experience",
        "failure",
        "2020-01-04T00:00:00Z",
        "2020-01-04T00:00:00Z",
        {"detail": "future"},
    )
    store.close()
    monkeypatch.setattr(memory, "HISTORICAL_DB", path)
    client = TestClient(app)
    response = client.get("/api/v1/memory/experiences", params={"cutoff": "2020-01-03T00:00:00Z"})
    assert response.status_code == 200
    assert response.json()["items"][0]["outcomes"] == []
    assert "private path" not in response.text
    response = client.get("/api/v1/memory/experiences", params={"cutoff": "2020-01-05T00:00:00Z"})
    assert response.json()["items"][0]["outcomes"][0]["id"] == "later"
    assert client.get("/api/v1/memory/experiences?cutoff=2020-01-05T00:00:00").status_code == 422
