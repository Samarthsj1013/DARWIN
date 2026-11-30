"""Trusted local candidate artifact verification for research reuse."""

import hashlib
import hmac
from pathlib import Path

import joblib


def load_candidate(path, metadata, expected, decision, *, trust=False):
    from darwin.adaptation.contracts import timestamp

    if not trust:
        raise ValueError("trusted local artifact authorization is required")
    if timestamp(metadata["available_at"]) >= timestamp(decision):
        raise ValueError("artifact unavailable at decision")
    for field in ("family", "feature_schema", "preprocessing", "calibration", "threshold"):
        if field not in metadata or field not in expected or metadata[field] != expected[field]:
            raise ValueError(f"incompatible or missing {field}")
    data = Path(path).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if not hmac.compare_digest(digest, metadata["artifact_sha256"]):
        raise ValueError("artifact checksum mismatch")
    # Load the verified bytes to avoid a separate file read between check and load.
    import io

    return joblib.load(io.BytesIO(data))
