# Phase 9 report — provisional, engineering acceptance not achieved

This is a recovery record, not a closure decision. Phase 9 remains in progress; the verification list and detailed requirements are not all satisfied. The underlying historical data are synthetic and previous results have not been reinterpreted as production evidence.

1. **Executive summary:** a local research application prototype connects preserved evidence, replay, bounded adaptation and an isolated registry simulation; substantial integration and verification work remains.
2. **Requirement matrix:** health, reference checksum, replay, adaptation, historical evidence and simulated transitions have been exercised. Detailed functionality across all nine pages, the full end-to-end suite and complete security and data-ingestion requirements remain incomplete.
3. **Architecture:** React/Vite client, FastAPI service, existing research engines, local SQLite jobs and separate simulation registry. See [application architecture](APPLICATION_ARCHITECTURE.md).
4. **Stack:** Python 3.12, FastAPI 0.165.0, Uvicorn 0.55.0, React 19.3.1, Vite 7.3.8 and TypeScript 5.9.3 in the observed environment. Package lock files record additional versions.
5. **Backend:** local `/api/v1` routes and allowlisted historical evidence access; application service coverage and schema validation are incomplete.
6. **Endpoints:** health, readiness, overview, jobs, replay, adaptation, explanation, decisions, historical drift/memory/registry, experiment catalog and simulation registry. OpenAPI is available at `/docs` while running.
7. **Frontend:** React with TanStack Query and Vite proxying. Several pages still expose raw structured evidence instead of the requested full interactive views.
8. **Design:** dark navigation and responsive layout, status notices and noncausal contribution bars. Full accessibility and usability validation remains pending.
9. **Overview:** reference provenance, checksum, simulation pointer and research limitations; missing comprehensive metrics and charts.
10. **Streaming:** bounded synthetic replay, scenario selection, polling, transaction predictions and timeline, and authorized cancellation; fine-grained progress and distribution visualizations remain incomplete.
11. **Drift:** preserved Phase 8 synthetic scenarios and explicit reliability limitations; requested incident exploration and detailed detector visualizations are incomplete.
12. **Adaptation:** explicit offline authorization, bounded strategy and budgets, actual Phase 5 candidate evaluation; detailed comparisons and independent UI tests remain incomplete.
13. **Memory:** historical Phase 6 analysis and classification B; experience retrieval and lifecycle exploration remain incomplete.
14. **Registry:** isolated Phase 7 simulation with explicit import, request, approval and execution. Full model detail, lineage visualization, integrity exploration and complete audit UI are incomplete.
15. **Explainability:** preserved prediction explanations and contribution charts identify their scale; global and interactive model/observation selection remain incomplete.
16. **Laboratory:** allowlisted, fingerprinted historical artifact catalog; full structured historical ingestion and experiment configuration exploration remain incomplete.
17. **Audit:** preserved decision records and simulation history are accessible; full filtering, pagination and audit coverage remain incomplete.
18. **Jobs:** local SQLite state and one child worker with interrupted-job classification and authorized cancellation; no hard isolation or multi-worker safety. See [job orchestration](JOB_ORCHESTRATION.md).
19. **Updates:** polling reflects persisted job state. Fine-grained progress and SSE are not implemented.
20. **Reference:** Phase 2 seed-42 logistic artifact with SHA-256 `bfc17805ab5560b670e32cd79358c7b13381fa8a2ee57ad49b3a3888a41a66b2`. Feature order matched its source report during local trusted inspection; full dtype validation is incomplete.
21. **Immutability:** checksum matched before and after the demonstrated replay, adaptation, promotion and rollback; this is not filesystem-level immutability.
22. **Engine integration:** Phase 3 replay, Phase 5 adaptation and Phase 7 registry service were executed; preserved Phase 6 and Phase 8 evidence is exposed. Complete Phase 6 and 8 interactive engine integration remains pending.
23. **Provenance:** supported historical artifacts have identifiers and SHA-256 fingerprints; comprehensive schema/version verification and run provenance remain incomplete.
24. **Demonstration:** synthetic replay, adaptation and isolated simulation were executed. A single reproducible all-engine demonstration workflow remains incomplete.
25. **Security:** loopback scope, bounded input, allowlisted paths and local explicit assertions. There is no production authentication, hard isolation or tamper-proof audit.
26. **Errors:** validation, bounded pagination on decisions, missing/corrupt artifact responses and generic external errors are partially implemented and tested; comprehensive error paths remain pending.
27. **Backend tests:** the latest full suite passed 104 tests with one warning in 194.46 seconds.
28. **Coverage:** the latest full run reported 77% statement coverage, not full branch coverage or a substitute for integrated tests.
29. **Frontend tests:** five Vitest API and formatting tests passed; required component and interaction coverage remains incomplete.
30. **TypeScript and lint:** TypeScript and ESLint passed at the latest recorded checkpoint.
31. **Build:** Vite production build succeeded; JS bundle 273.78 kB, gzip 84.22 kB.
32. **Browser:** Playwright smoke navigated nine pages, checked unauthorized replay and captured mobile and desktop screenshots; separate browser workflows executed replay, adaptation, simulated promotion and rollback. The full 18 required workflows have not been verified.
33. **Integration:** replay `phase3-d8f20dbdfd7a4f87a4859e2d5ecf5075` processed 500 synthetic transactions with 440 arrived labels; adaptation `adaptation-a3c625386ca34b3ba6a3acbf122e0d73` recommended one candidate on comparison evidence, without promotion. Simulated promotion, duplicate rejection and rollback were observed; state persisted on restart.
34. **Performance:** the cited replay recorded 23.03 engine seconds; the first synthetic adaptation recorded 0.238 training seconds and 0.045 evaluation seconds. These observations are local measurements, not scalability claims. Required API, dashboard and registry timings are incomplete.
35. **Screenshots:** `artifacts/phase9/browser-sLtO5L`, `artifacts/phase9/workflows-7E84v1` and `artifacts/phase9/lifecycle-browser-e1vPWy` are ignored generated artifacts. Screenshots were visually inspected for overview, mobile layout and explanation charts; comprehensive visual review is pending.
36. **Files:** application source under `src/darwin/application`, React source and tests under `frontend`, API tests under `tests/unit/test_application.py`, smoke scripts under `scripts/phase9_*`, and Phase 9 documentation under `docs`. Git status must be rechecked before closure.
37. **Commands:** Windows PowerShell installation and separate local startup commands are in [demo guide](DEMO_GUIDE.md).
38. **URLs:** verified locally: frontend `http://127.0.0.1:5178/`, backend `http://127.0.0.1:8765/`.
39. **Acceptance:** **not accepted**; full functionality, browser workflows, tests and documentation verification remain outstanding.
40. **Limitations:** failed Phase 4.6 concept detection, Phase 6 classification B, Phase 8 stationary false-shift finding, no real fraud validation, no SHAP, noncausal explanations, local unauthenticated assertions, no production champion or deployment.
41. **Future Phase 10:** independent comparative research evaluation is planned only after Phase 9 is accepted and separate authorization is given; it has not begun.
42. **Concepts:** chronological evaluation prevents future information leakage; delayed labels are not negative labels; comparison evidence differs from later outcomes; a simulation pointer is not a production deployment; a checksum detects change but does not stop it.
43. **Closure decision:** Phase 9 remains open. Do not claim engineering completeness until the specified integration criteria and full verification pass.
