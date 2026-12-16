# Python Error Detective

An ontology-based Intelligent Tutoring System (ITS) that diagnoses five categories of beginner Python errors
(SyntaxError, IndentationError, NameError, IndexError, TypeError), explains the likely **misconception** behind each,
and adapts hints and practice with a transparent rule-based **Misconception Fingerprint**.
Built for COM7032M Artificial Intelligence, York St John University (individual portfolio, 2026).

* Knowledge lives in an OWL ontology (`ontology/python_errors.owl`) that opens in Protégé and is read at run time with Owlready2.
* Learner code is **never executed**: it is parsed with `ast` and checked by static rules.
* Everything runs locally; no internet connection or paid service is needed.

## Install and run (Linux)

Requirements: Python 3.10+ and, only for the optional reasoner check, Java 11+ (`java -version`).

```bash
cd python-error-detective
./run.sh                       # easiest: sets everything up and starts the app
```

Or step by step:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py          # opens http://localhost:8501
```

For a guided tour and a way to check the ontology connection, see `MARKER_GUIDE.md`.

## Tests

```bash
pytest                         # 187 tests, about 10 seconds (includes the HermiT reasoner check, needs Java)
pytest -m "not reasoner"       # skip the Java-based reasoner test


```

## Regenerating the ontology

```bash
python ontology/build_exercises.py   # writes data/exercises.json
python ontology/build_ontology.py    # writes ontology/python_errors.owl (RDF/XML)
```
Open `ontology/python_errors.owl` in Protégé (File > Open), then Reasoner > HermiT > Start reasoner.

## Layout

| Path | Purpose |
|---|---|
| `app.py` | Streamlit interface (six sections) |
| `ped/ontology_loader.py` | Owlready2 loading, queries, reasoner check, OWL export of a learner fingerprint |
| `ped/error_detector.py` | Parser layer + static-analysis rules (no code execution) |
| `ped/fingerprint.py` | Misconception Fingerprint: weights, recurring detection, hint level, recommendations |
| `ped/tutor.py` | Builds explanations and grades answers |
| `ped/storage.py` | Local JSON attempt log (`data/learners/`, git-ignored) |
| `ontology/` | Knowledge content, OWL generator, `python_errors.owl` |
| `data/exercises.json` | Exercise wording, options and feedback |
| `tests/` | pytest suite including benchmark and ground-truth checks |
| `docs/` | Test results, evaluation, figures, logs, source verification, report build files |

## Environment variables (optional)

`PED_DATA_DIR` (learner logs), `PED_ONTOLOGY_PATH` (alternative OWL file).

## Known limitations

Five error categories only; NameError/TypeError/IndexError are predicted for common static patterns, not discovered by running code;
no user study has been carried out. See the report and the About page.
