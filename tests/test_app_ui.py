import json
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "app.py"
PAGES = ["Home", "Error Detective", "Learn Python Errors", "Practice and Quizzes", "My Learning Progress", "About the System"]

@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("PED_DATA_DIR", str(tmp_path))
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.run()
    return at

def goto(at, page):
    at.sidebar.radio[0].set_value(page).run()
    return at

@pytest.mark.parametrize("page", PAGES, ids=[f"UI0{i + 1}" for i in range(6)])
def test_pages_render_without_exception(app, page):
    """UI-01..06: every section renders for a new learner without raising."""
    goto(app, page)
    assert not app.exception

def test_UI07_detective_flow_and_progressive_hints(app, tmp_path):
    """UI-07: load example, diagnose, reveal next hint; the attempt is logged."""
    goto(app, "Error Detective")
    opt = [o for o in app.selectbox[0].options if "ScopeLeak" in o][0]
    app.selectbox[0].set_value(opt).run()
    app.button[0].click().run()
    assert any("NameError" in e.value for e in app.error)
    first = len([i for i in app.info if i.value.startswith("Hint")])
    nxt = [b for b in app.button if b.label == "Show next hint"][0]
    nxt.click().run()
    assert len([i for i in app.info if i.value.startswith("Hint")]) == first + 1
    assert len(json.loads(next(tmp_path.glob("*.json")).read_text())["events"]) == 1

def test_UI08_detective_invalid_and_valid_input(app):
    """UI-08: empty input warns; valid code reports no supported error."""
    goto(app, "Error Detective")
    app.button[0].click().run()
    assert app.warning and not app.exception
    app.text_area[0].set_value("print('hi')\n").run()
    app.button[0].click().run()
    assert app.success and not app.exception

def test_UI09_practice_answer_is_graded_and_logged(app, tmp_path):
    """UI-09: answering a practice question shows feedback and logs the attempt."""
    goto(app, "Practice and Quizzes")
    radio = [r for r in app.radio if r.label == "Your answer"][0]
    radio.set_value(radio.options[0]).run()
    [b for b in app.button if b.label == "Check answer"][0].click().run()
    assert (app.success or app.error) and not app.exception
    assert len(json.loads(next(tmp_path.glob("*.json")).read_text())["events"]) == 1

def test_UI10_progress_reflects_recorded_data(app):
    """UI-10: progress page shows metrics only after attempts exist."""
    goto(app, "My Learning Progress")
    assert any("Nothing to show" in i.value for i in app.info)
    goto(app, "Error Detective")
    app.text_area[0].set_value("print(zzz)\n").run()
    app.button[0].click().run()
    goto(app, "My Learning Progress")
    assert app.metric and not app.exception

def test_UI11_invalid_learner_name_is_handled(app):
    """UI-11: an unsafe learner name is rejected with a message, not an exception."""
    app.sidebar.text_input[0].set_value("../evil").run()
    assert app.sidebar.error and not app.exception

def test_UI12_missing_ontology_shows_message(tmp_path, monkeypatch):
    """UI-12: if the ontology cannot be loaded the app explains it instead of crashing."""
    monkeypatch.setenv("PED_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("PED_ONTOLOGY_PATH", str(tmp_path / "missing.owl"))
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert at.error and not at.exception
    assert any("ontology" in e.value.lower() for e in at.error)
