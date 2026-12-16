import pytest
from ped.storage import InvalidLearnerName, validate_name

def test_STO01_log_and_load(store):
    """STO-01: logged events persist and reload in order."""
    store.log("amy", source="detective", error_type="NameError", misconception="M_ScopeLeak", correct=False)
    store.log("amy", source="practice", error_type="NameError", misconception="M_ScopeLeak", correct=True, exercise_id="EX09", difficulty=3)
    ev = store.load("amy")
    assert [e["source"] for e in ev] == ["detective", "practice"]

@pytest.mark.parametrize("bad", ["", "../etc/passwd", "a b", "x" * 33, "name;rm", None])
def test_STO02_rejects_unsafe_names(bad):
    """STO-02: learner names that could escape the data folder are rejected."""
    with pytest.raises(InvalidLearnerName):
        validate_name(bad)

def test_STO03_corrupt_file_recovers(store, tmp_path):
    """STO-03: a corrupt log is set aside and the learner starts clean."""
    (tmp_path / "bob.json").write_text("{not json")
    assert store.load("bob") == []
    assert (tmp_path / "bob.corrupt").exists()

def test_STO04_reset(store):
    """STO-04: reset deletes the learner's data."""
    store.log("cy", source="detective", error_type="NameError", misconception=None, correct=False)
    store.reset("cy")
    assert store.load("cy") == []

def test_STO05_invalid_source(store):
    """STO-05: unknown event source is refused."""
    with pytest.raises(ValueError):
        store.log("dee", source="other", error_type=None, misconception=None, correct=True)
