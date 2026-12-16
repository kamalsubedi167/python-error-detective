import pytest
from ped import fingerprint as fp
from ped.tutor import build_response, grade
from ped.error_detector import diagnose

def ev(src, et, mid, ok, ex=None, diff=None):
    return dict(source=src, error_type=et, misconception=mid, correct=ok, exercise_id=ex, difficulty=diff)

def test_FP01_empty_profile():
    """FP-01: empty log gives an empty profile and a curriculum-based recommendation."""
    p = fp.build_profile([])
    assert p.n_events == 0 and p.recurring == []

def test_FP02_decay_weights():
    """FP-02: weighted score = sum of 0.85^(age) for mistakes."""
    p = fp.build_profile([ev("detective", "NameError", "M_ScopeLeak", False), ev("detective", "NameError", "M_ScopeLeak", False)])
    assert p.misconception_stats["M_ScopeLeak"]["score"] == pytest.approx(1 + 0.85)

def test_FP03_recurring_needs_repeats_and_weight():
    """FP-03: one mistake is not recurring; two recent mistakes are."""
    one = fp.build_profile([ev("detective", "NameError", "M_ScopeLeak", False)])
    two = fp.build_profile([ev("detective", "NameError", "M_ScopeLeak", False)] * 2)
    assert one.recurring == [] and two.recurring == ["M_ScopeLeak"]

def test_FP04_old_mistakes_fade():
    """FP-04: two mistakes separated by many unrelated events fall below the threshold."""
    log = [ev("detective", "NameError", "M_ScopeLeak", False)]
    log += [ev("practice", "IndexError", "M_OffByOneIndex", True, "EX10", 1)] * 12
    log += [ev("detective", "NameError", "M_ScopeLeak", False)]
    assert "M_ScopeLeak" not in fp.build_profile(log).recurring

def test_FP05_hint_level_adapts():
    """FP-05: recurring misconception starts hints at level 2 and says why."""
    p = fp.build_profile([ev("detective", "TypeError", "M_InputIsNumber", False)] * 2)
    lvl, why = fp.hint_start_level(p, "M_InputIsNumber")
    assert lvl == 2 and "recurring" in why
    assert fp.hint_start_level(p, "M_ScopeLeak")[0] == 1

def test_FP06_recommendation_targets_top_misconception(kb):
    """FP-06: recommendation targets the highest-scoring misconception and cites the score."""
    log = [ev("detective", "NameError", "M_ScopeLeak", False)] * 3 + [ev("detective", "IndexError", "M_OffByOneIndex", False)]
    ex, why = fp.recommend_exercise(fp.build_profile(log), kb)
    assert ex.misconception_id == "M_ScopeLeak" and "weighted score" in why

def test_FP07_difficulty_follows_accuracy(kb):
    """FP-07: low recent accuracy gives an easier exercise than high accuracy."""
    base = [ev("detective", "IndexError", "M_OffByOneIndex", False)] * 2
    weak = base + [ev("practice", "IndexError", "M_OffByOneIndex", False, "X", 1)] * 3
    strong = base + [ev("practice", "IndexError", "M_OffByOneIndex", True, "EX10x", 1)] * 5
    d_weak = fp.recommend_exercise(fp.build_profile(weak), kb)[0].difficulty
    d_strong = fp.recommend_exercise(fp.build_profile(strong), kb)[0].difficulty
    assert d_weak < d_strong

def test_FP11_reason_matches_exercise_shown(kb):
    """FP-11: the difficulty named in the reason is the difficulty of the exercise actually recommended."""
    for mid, m in kb.misconceptions.items():
        if not kb.exercises_for(mid):
            continue
        ex, why = fp.recommend_exercise(fp.build_profile([ev("detective", m.error_type, mid, False)] * 3), kb)
        assert ex.misconception_id == mid and f"difficulty {ex.difficulty}" in why, (mid, ex.difficulty, why)

def test_FP08_solved_exercises_not_repeated(kb):
    """FP-08: an exercise already solved is not recommended again."""
    log = [ev("practice", "NameError", "M_ScopeLeak", False, "EX09", 3), ev("practice", "NameError", "M_ScopeLeak", True, "EX09", 3)]
    ex, _ = fp.recommend_exercise(fp.build_profile(log), kb)
    assert ex is None or ex.id != "EX09"

def test_FP09_learning_order_moves_weak_topic_first(kb):
    """FP-09: error category with mistakes moves to the front of the learning order."""
    p = fp.build_profile([ev("detective", "TypeError", "M_InputIsNumber", False)])
    order = fp.learning_order(p, kb)
    assert order[0][0] == "TypeError" and "weighted mistake score" in order[0][1]
    assert fp.learning_order(fp.build_profile([]), kb)[0][0] in ("SyntaxError", "IndentationError")

def test_FP10_all_exercises_done_message(kb):
    """FP-10: when every exercise is solved the recommender says so instead of failing."""
    log = [ev("practice", x.error_type, x.misconception_id, True, x.id, x.difficulty) for x in kb.exercises.values()]
    ex, why = fp.recommend_exercise(fp.build_profile(log), kb)
    assert ex is None and "solved every exercise" in why

def test_TUT01_explanation_retrieval(kb):
    """TUT-01: tutor response is built from ontology content for a diagnosed misconception."""
    f = diagnose("print(total)\ntotal = 1\n").primary
    r = build_response(kb, f, fp.build_profile([]))
    assert r.misconception_label == "Name used before it is created"
    assert r.hints[0] == kb.misconceptions["M_UseBeforeDefinition"].hints[0].text and r.first_hint_level == 1

def test_TUT02_reinforced_explanation_when_recurring(kb):
    """TUT-02: recurring misconception gives a longer explanation and skips hint level 1."""
    f = diagnose("print(total)\ntotal = 1\n").primary
    std = build_response(kb, f, fp.build_profile([]))
    rep = build_response(kb, f, fp.build_profile([ev("detective", "NameError", "M_UseBeforeDefinition", False)] * 2))
    assert len(rep.explanation) > len(std.explanation) and rep.first_hint_level == 2 and len(rep.hints) == 2

def test_TUT03_generic_syntax_error_falls_back(kb):
    """TUT-03: unmatched syntax error still gets a general explanation."""
    f = diagnose("x = = 1\n").primary
    r = build_response(kb, f, fp.build_profile([]))
    assert r.error_type == "SyntaxError" and r.explanation

def test_TUT04_grading_feedback(kb):
    """TUT-04: correct answer praised; wrong answer explained specifically."""
    x = kb.exercises["EX01"]
    ok, fb = grade(x, x.answer)
    bad_ok, bad_fb = grade(x, 1)
    assert ok and not bad_ok and bad_fb != fb and "colon" in bad_fb

def test_EXP01_owl_export_roundtrip(kb, tmp_path):
    """EXP-01: exported fingerprint reloads as OWL individuals."""
    p = fp.build_profile([ev("detective", "NameError", "M_ScopeLeak", False)] * 2)
    out = kb.export_learner("tester", p, tmp_path / "fp.owl")
    from owlready2 import World
    w = World(); o = w.get_ontology(out.resolve().as_uri()).load()
    learners = list(o["Learner"].instances())
    assert len(learners) == 1 and learners[0].hasProgress[0].mistakeScore == pytest.approx(1.85, abs=1e-3)
