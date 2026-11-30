# Phase 6 memory ablation study

The frozen ablation configuration used two previously untouched synthetic recurring-conditional seeds, 3401–3402, with two authorized research opportunities per seed and the same two-candidate budget and current-cohort validation for each policy. The isolated snapshot's source/configuration before-and-after fingerprints match, and all 24 policy-episode champion checksums remained unchanged. Full artifacts and a machine-readable results file are in `artifacts/outputs/p6-afcc47da4f5f` (see its manifest). The ablation-only exclusion correction and its separate source fingerprint are documented in [the frozen protocol](PHASE_6_PROTOCOL.md).

| Policy | Episodes | Evaluated candidates | Historical loads | Recommendations | Mean later AP | Mean measured episode seconds |
|---|---:|---:|---:|---:|---:|---:|
| Full memory with reuse | 4 | 8 | 2 | 1 | 0.057718 | 5.001 |
| Without similarity | 4 | 8 | 2 | 1 | 0.057718 | 4.727 |
| Without negative experiences | 4 | 8 | 2 | 1 | 0.057718 | 4.765 |
| Without cost weighting | 4 | 8 | 2 | 1 | 0.057718 | 4.432 |
| Without historical model reuse | 4 | 8 | 0 | 1 | 0.057718 | 5.283 |
| Without experience-quality weighting | 4 | 8 | 2 | 1 | 0.057718 | 4.428 |

The negative-experience ablation actually excluded one experience; all variants fell back twice. These four episodes per condition do not establish that any component improves or harms performance. Runtime differences are descriptive measurements from one machine and are too small a study to attribute reliably to a component. Retrospective AP refers to the selected candidate when there was a recommendation and otherwise to the frozen champion; it is not operational recovery.
