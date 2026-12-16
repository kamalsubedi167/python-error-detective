import json
import shutil
import pytest
from ped.ontology_loader import OntologyUnavailable, load_kb
from .helpers import run_snippet

def test_ONT01_load_counts(kb):
    """ONT-01: ontology loads and exposes expected content."""
    assert set(kb.errors) == {"SyntaxError", "IndentationError", "NameError", "TypeError", "IndexError"}
    assert len(kb.misconceptions) == 13 and len(kb.exercises) == 15 and len(kb.concepts) == 8

def test_ONT02_indentation_is_subclass_of_syntax(kb):
    """ONT-02: class hierarchy mirrors Python (IndentationError under SyntaxError)."""
    assert kb.errors["IndentationError"].parent == "SyntaxError"
    assert kb.errors["NameError"].parent is None

def test_ONT03_completeness(kb):
    """ONT-03: every error and misconception has the knowledge the tutor needs."""
    for e in kb.errors.values():
        assert e.description and e.explanation and e.solution and e.causes and e.examples
    for m in kb.misconceptions.values():
        assert [h.level for h in m.hints] == [1, 2, 3]
        assert m.exercise_ids and m.error_type in kb.errors and m.concept in kb.concepts

def test_ONT04_prerequisite_relation(kb):
    """ONT-04: concept prerequisite relation is retrievable."""
    assert "Concept_Variables" in kb.misconceptions["M_ScopeLeak"].prerequisites
    assert "builds on" in kb.concept_chain("M_ScopeLeak")

def test_ONT05_missing_file_raises(tmp_path):
    """ONT-05: missing ontology file raises OntologyUnavailable (app shows a message instead of crashing)."""
    with pytest.raises(OntologyUnavailable):
        load_kb(tmp_path / "nope.owl")

def test_ONT06_corrupt_file_raises(tmp_path):
    """ONT-06: corrupt ontology file raises OntologyUnavailable."""
    bad = tmp_path / "bad.owl"; bad.write_text("<not really owl>")
    with pytest.raises(OntologyUnavailable):
        load_kb(bad)

def test_ONT07_exercise_json_ontology_mismatch(tmp_path):
    """ONT-07: exercise JSON referring to an id absent from the ontology is rejected."""
    from ped.ontology_loader import EXERCISES_PATH
    data = json.loads(EXERCISES_PATH.read_text()); data.append(dict(data[0], id="EX99"))
    p = tmp_path / "ex.json"; p.write_text(json.dumps(data))
    with pytest.raises(OntologyUnavailable):
        load_kb(exercises_path=p)

@pytest.mark.reasoner
def test_ONT08_hermit_consistency(kb):
    """ONT-08: HermiT reasoner reports the ontology consistent with no unsatisfiable classes."""
    assert kb.check_consistency() is True

def test_CON01_curated_examples_really_fail_and_fixes_run(kb):
    """CON-01: each incorrect CodeExample raises its declared error when run; each corrected version runs cleanly."""
    for ex in kb.all_examples():
        raised = run_snippet(ex.bad)
        expected = ex.error_type
        assert raised == expected, f"{ex.id}: expected {expected}, got {raised}"
        assert run_snippet(ex.good) is None, f"{ex.id}: corrected code still fails"

def test_CON02_exercise_content_verified(kb):
    """CON-02: every exercise snippet raises its declared expected_error; answer indexes are valid."""
    for x in kb.exercises.values():
        assert run_snippet(x.code) == x.expected_error, x.id
        assert 0 <= x.answer < len(x.options)
        assert set(x.feedback_wrong) == {str(i) for i in range(len(x.options)) if i != x.answer}, x.id
