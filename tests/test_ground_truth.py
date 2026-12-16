"""Verify the benchmark labels themselves by actually running each snippet in a subprocess."""
import pytest
from .benchmark_cases import CASES
from .helpers import run_snippet

@pytest.mark.parametrize("cid,code,et,mid", CASES, ids=[c[0] for c in CASES])
def test_GT_benchmark_label_is_true(cid, code, et, mid):
    """GT-*: the labelled error is what Python really raises (or nothing for valid programs)."""
    raised = run_snippet(code)
    if et is None:
        assert raised is None
    elif et in ("SyntaxError", "IndentationError"):
        assert raised in ("SyntaxError", "IndentationError", "TabError")
        if et == "IndentationError":
            assert raised in ("IndentationError", "TabError")
    else:
        assert raised == et or (et == "NameError" and raised == "UnboundLocalError")
