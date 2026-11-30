"""Read a preserved memory store using the existing as-of-time retrieval contract."""

import sqlite3

from darwin.application.evidence import OUTPUT
from darwin.memory.store import MemoryStore

HISTORICAL_DB = (
    OUTPUT / "p6-4409c5991c8b" / "runs" / "s-29a248fda3" / "p-2df5fadb83" / "memory.sqlite"
)


class ReadOnlyMemory(MemoryStore):
    def __init__(self, path):
        if not path.is_file():
            raise FileNotFoundError("Historical memory unavailable")
        self.db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)


def experiences(cutoff):
    store = ReadOnlyMemory(HISTORICAL_DB)
    try:
        records = store.as_of("stream", cutoff)
        return [
            {
                "id": item["id"],
                "decision": item["decision"],
                "fingerprint": item["fingerprint"],
                "strategy": item["metadata"].get("strategy"),
                "outcomes": [
                    {"id": o["id"], "kind": o["kind"], "available": o["available"]}
                    for o in item["outcomes"]
                ],
            }
            for item in records
        ]
    finally:
        store.close()
