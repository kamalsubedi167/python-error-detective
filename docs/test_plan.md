# Test plan (written before the final test run)

| Area | IDs | Objective | Method |
|---|---|---|---|
| Ontology loading | ONT-01..07 | Content loads, hierarchy matches Python, every error/misconception is complete, bad files fail safely | pytest, Owlready2 |
| Reasoner | ONT-08 | Ontology is logically consistent | HermiT via Owlready2 (needs Java) |
| Content truth | CON-01, CON-02 | Each incorrect example/exercise really raises its declared error; fixes run | Curated snippets run in a separate interpreter |
| Error identification | DET-01..14, DOK-01..13, BEN-* | Correct category and misconception for 13 curated + 34 independent snippets; 14 valid programs give no finding | pytest parametrised |
| Ground truth | GT-* | Benchmark labels are what Python really raises | Run each snippet in a subprocess |
| Invalid input and safety | INV-01/02, SEC-01/02 | Empty, huge, null-byte or nested input handled; learner code never executed; no exec/eval in code | pytest, AST inspection |
| Explanations and hints | TUT-01..04 | Content retrieved from ontology; recurring misconception gets level-2 hints and fuller explanation; grading feedback specific | pytest |
| Adaptive learning | FP-01..11 | Decay weights, recurring rule, difficulty selection, no repeated solved exercise, ordering, completion message | pytest |
| Export | EXP-01 | Fingerprint exported as OWL individuals reloads | pytest |
| Storage | STO-01..05 | Persistence, unsafe names rejected, corrupt file recovery, reset | pytest |
| User interface | UI-01..12 | Six sections render, detective and practice flows work and log, invalid name and missing ontology handled | Streamlit AppTest (automated, headless) |
| Usability | Learner-facing clarity | Manual, performed by the student |

Results: `docs/test_results.md` (generated from the real run by `docs/make_test_report.py`).
