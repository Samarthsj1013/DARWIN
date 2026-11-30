# Local security boundary — incomplete

This is a loopback research prototype. Request size and job parameters are bounded, CORS is restricted, output identifiers are validated, supported evidence paths are allowlisted, external errors are generic, and registry writes use the existing transactional service. The research reference artifact is separate from the simulation database. Historical joblib must only be loaded when trusted and checksum verified.

An authorization checkbox and a local operator string are not authentication or authorization against a malicious local user. Files, SQLite, child workers and audit logs are not hardened, signed or tamper-proof. The API does not yet provide hard resource isolation, complete artifact schema validation, robust multi-process coordination, complete audit coverage or production security. Do not expose it publicly.
