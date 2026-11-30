# Application API — incomplete

Local OpenAPI is at `http://127.0.0.1:8765/docs`. Implemented routes under `/api/v1` include health, readiness, overview, explanations, decisions, drift scenarios, historical memory analysis, historical registry, an allowlisted experiment catalog, jobs, authorized synthetic replays and adaptations, and isolated registry simulation import, request, decision and execution. Simulation writes require an explicit local operator assertion and authorization boolean; they are not authenticated identity. A research recommendation never promotes automatically.

Historical outcomes are retrospective and must not be used as information available at an earlier decision time. Replay monitoring reports labels received as of virtual time and does not reveal which unresolved labels will never arrive. The catalog checks JSON-object shape and fingerprints supported files, but full per-version schema validation and a comprehensive dataset API remain pending.
