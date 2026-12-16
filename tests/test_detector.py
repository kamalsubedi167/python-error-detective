import os
import pytest
from ped.error_detector import diagnose, MAX_CHARS
from ontology.knowledge_data import MISCONCEPTIONS
from .benchmark_cases import CASES

KB_CASES = [(m, d["error"], d["example"]["bad"], d["example"]["good"]) for m, d in MISCONCEPTIONS.items()]

@pytest.mark.parametrize("mid,et,bad,good", KB_CASES, ids=[f"DET{i + 1:02d}" for i in range(len(KB_CASES))])
def test_detects_each_misconception(mid, et, bad, good):
    """DET-01..13: each curated incorrect example is diagnosed with the right category and misconception."""
    p = diagnose(bad).primary
    assert p is not None and (p.error_type, p.misconception_id) == (et, mid)

@pytest.mark.parametrize("mid,et,bad,good", KB_CASES, ids=[f"DOK{i + 1:02d}" for i in range(len(KB_CASES))])
def test_corrected_examples_pass(mid, et, bad, good):
    """DOK-01..13: the corrected versions raise no findings."""
    assert diagnose(good).status == "ok"

@pytest.mark.parametrize("cid,code,et,mid", [c for c in CASES if not c[0].startswith("O")],
                         ids=[c[0] for c in CASES if not c[0].startswith("O")])
def test_benchmark_cases(cid, code, et, mid):
    """BEN-*: independent benchmark snippets (supported patterns and valid programs)."""
    d = diagnose(code)
    if et is None:
        assert d.status == "ok", f"false positive: {d.findings}"
    else:
        assert d.primary and (d.primary.error_type, d.primary.misconception_id) == (et, mid)

@pytest.mark.parametrize("bad", ["", "   \n", None, 42, "x = 1\x00", "x = 1\n" * 300, "a" * (MAX_CHARS + 1)],
                         ids=["empty", "blank", "none", "int", "null", "toomanylines", "toolong"])
def test_INV01_invalid_inputs(bad):
    """INV-01: invalid input yields a friendly status, never an exception."""
    d = diagnose(bad)
    assert d.status == "invalid_input" and d.note

def test_INV02_deeply_nested_input_is_handled():
    """INV-02: pathological nesting does not crash the analyser."""
    d = diagnose("x = " + "(" * 150 + "1" + ")" * 150 + "\n")
    assert d.status in ("ok", "error_found", "invalid_input")

def test_SEC01_learner_code_is_never_executed(tmp_path):
    """SEC-01: code that would create a file if run leaves no trace (analysis is static)."""
    marker = tmp_path / "pwned.txt"
    code = f"open({str(marker)!r}, 'w').write('x')\nimport os\nos.system('touch {marker}')\nprint(undefined_name)\n"
    d = diagnose(code)
    assert not marker.exists()
    assert d.primary.error_type == "NameError"

def test_SEC02_no_dynamic_execution_in_source():
    """SEC-02: the analyser package contains no exec/eval/compile-to-run calls."""
    import ast, pathlib
    for f in pathlib.Path("ped").glob("*.py"):
        tree = ast.parse(f.read_text())
        calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        assert not calls & {"exec", "eval", "compile"}, f
        if f.name == "error_detector.py":  # the module that handles learner code
            imports = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
            assert not imports & {"subprocess", "os", "sys", "importlib"}, f

def test_DET14_findings_include_certainty_source():
    """DET-14: parser findings are labelled 'parser', static ones 'static-analysis'."""
    assert diagnose("if x\n    pass\n").primary.source == "parser"
    assert diagnose("print(zzz)\n").primary.source == "static-analysis"
