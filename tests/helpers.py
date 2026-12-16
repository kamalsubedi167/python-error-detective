import os, subprocess, sys, tempfile

def run_snippet(code: str, stdin: str = "7\n"):
    """Run CURATED test content (never learner input) in a separate interpreter. Returns the exception name or None."""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(code)
        path = f.name
    try:
        r = subprocess.run([sys.executable, path], input=stdin, capture_output=True, text=True, timeout=10)
    finally:
        os.unlink(path)
    if r.returncode == 0:
        return None
    last = [ln for ln in r.stderr.strip().splitlines() if ln.strip()][-1]
    return last.split(":")[0].strip()
