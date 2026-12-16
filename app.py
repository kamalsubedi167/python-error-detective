"""Python Error Detective - Streamlit interface.  Run:  streamlit run app.py"""
import random
import tempfile
from pathlib import Path

import streamlit as st

from ped import fingerprint as fp
from ped.error_detector import diagnose
from ped.ontology_loader import OntologyUnavailable, default_ontology_path, load_kb
from ped.storage import InvalidLearnerName, LearnerStore, validate_name
from ped.tutor import build_response, grade

PAGES = ["Home", "Error Detective", "Learn Python Errors", "Practice and Quizzes", "My Learning Progress", "About the System"]

st.set_page_config(page_title="Python Error Detective", page_icon="🔍", layout="wide")


@st.cache_resource(show_spinner="Loading ontology...")
def get_kb(ontology_path: str):
    try:
        return load_kb(Path(ontology_path)), None
    except OntologyUnavailable as exc:
        return None, str(exc)


def current_profile(store, name):
    return fp.build_profile(store.load(name))


def pct(x):
    return "n/a" if x is None else f"{x:.0%}"


# ----------------------------------------------------------------------- sidebar
kb, kb_error = get_kb(str(default_ontology_path()))
store = LearnerStore()
st.sidebar.title("🔍 Python Error Detective")
learner = st.sidebar.text_input("Learner name", value="learner", key="learner_name", max_chars=32)
try:
    validate_name(learner)
    name_ok = True
except InvalidLearnerName as exc:
    name_ok = False
    st.sidebar.error(str(exc))
page = st.sidebar.radio("Go to", PAGES, key="page")

if kb is None:
    st.error("The ontology could not be loaded, so tutoring content is unavailable.")
    st.info(f"Details: {kb_error}\n\nRegenerate it with `python ontology/build_ontology.py`, then restart the app.")
    st.stop()
if not name_ok:
    st.warning("Enter a valid learner name in the sidebar to continue.")
    st.stop()

profile = current_profile(store, learner)


# --------------------------------------------------------------------------- Home
def page_home():
    st.title("Python Error Detective")
    st.write("An ontology-based tutor that explains *why* a Python error happened, which misconception may sit behind it, "
             "and adapts hints and practice to your own mistake pattern (the **Misconception Fingerprint**).")
    c1, c2, c3 = st.columns(3)
    solved = len(profile.solved_exercises)
    attempts = sum(v["attempts"] for v in profile.practice.values())
    correct = sum(v["correct"] for v in profile.practice.values())
    c1.metric("Code diagnoses", profile.diagnoses)
    c2.metric("Practice answers", attempts)
    c3.metric("Practice accuracy", pct(correct / attempts) if attempts else "n/a")
    if not profile.n_events:
        st.info("No attempts are recorded yet. Start with the **Error Detective** or **Practice** page.")
    else:
        ex, why = fp.recommend_exercise(profile, kb)
        st.subheader("Suggested next step")
        st.write(why)
        st.caption(f"Exercises solved so far: {solved} of {len(kb.exercises)}.")


# ------------------------------------------------------------------ Error Detective
def _load_example():
    label = st.session_state.get("example_choice")
    ex = {f"{e.id.replace('CE_', '')} ({e.error_type})": e for e in kb.all_examples()}.get(label)
    st.session_state["code"] = ex.bad if ex else ""
    st.session_state.pop("diag", None)


def page_detective():
    st.title("Error Detective")
    st.caption("Your code is parsed and analysed statically. It is **never executed**.")
    labels = ["(write my own)"] + [f"{e.id.replace('CE_', '')} ({e.error_type})" for e in kb.all_examples()]
    st.selectbox("Load an example", labels, key="example_choice", on_change=_load_example)
    code = st.text_area("Python code", key="code", height=220)
    if st.button("Diagnose", type="primary"):
        diag = diagnose(code)
        st.session_state["diag"] = diag
        st.session_state["hints_shown"] = 1
        st.session_state["show_solution"] = False
        st.session_state["diag_profile"] = profile  # profile *before* this mistake, used for adaptation
        if diag.status == "error_found" and diag.primary:
            f = diag.primary
            store.log(learner, source="detective", error_type=f.error_type, misconception=f.misconception_id, correct=False)
    diag = st.session_state.get("diag")
    if not diag:
        return
    if diag.status == "invalid_input":
        st.warning(diag.note)
        return
    if diag.status == "ok":
        st.success(diag.note)
        return
    f = diag.primary
    prof = st.session_state.get("diag_profile", profile)
    resp = build_response(kb, f, prof)
    certainty = "certain (reported by Python's parser)" if f.source == "parser" else "heuristic (static analysis; code not run)"
    st.error(f"**{f.error_type}** at line {f.line}: `{f.python_message}`")
    st.caption(f"Confidence: {certainty}")
    if len(diag.findings) > 1:
        with st.expander(f"{len(diag.findings) - 1} other possible issue(s)"):
            for o in diag.findings[1:]:
                st.write(f"Line {o.line}: **{o.error_type}** - {o.python_message}")
    st.subheader("What went wrong")
    st.write(resp.error_description)
    st.write(f.evidence)
    if resp.misconception_label:
        st.subheader("Possible misconception")
        st.write(f"**{resp.misconception_label}**")
    st.write(resp.explanation)
    if resp.causes:
        st.write("**Common cause:** " + " ".join(resp.causes))
    st.subheader("Hints")
    shown = min(st.session_state.get("hints_shown", 1), max(len(resp.hints), 1))
    for i, h in enumerate(resp.hints[:shown]):
        st.info(f"Hint {resp.first_hint_level + i}: {h}")
    if shown < len(resp.hints):
        if st.button("Show next hint"):
            st.session_state["hints_shown"] = shown + 1
            st.rerun()
    if st.button("Show the fix"):
        st.session_state["show_solution"] = True
    if st.session_state.get("show_solution"):
        st.success(resp.solution)
        if resp.example_bad:
            c1, c2 = st.columns(2)
            c1.caption("Typical incorrect code")
            c1.code(resp.example_bad, language="python")
            c2.caption("Corrected code")
            c2.code(resp.example_good, language="python")
    with st.expander("Why am I seeing this? (Fingerprint reasoning)"):
        for r in resp.rationale:
            st.write("- " + r)
        if resp.concept:
            st.write(f"- Concept involved: {resp.concept}")


# ------------------------------------------------------------------------- Learn
def page_learn():
    st.title("Learn Python Errors")
    order = fp.learning_order(profile, kb)
    st.caption("Topics are ordered for you. Hover each reason below to see why.")
    names = [e for e, _ in order]
    reasons = dict(order)
    choice = st.selectbox("Choose an error category", names, key="learn_choice",
                          format_func=lambda n: f"{names.index(n) + 1}. {n}")
    st.caption(reasons[choice])
    e = kb.errors[choice]
    st.header(choice)
    st.write(e.description)
    st.write(e.explanation)
    if e.parent:
        st.caption(f"{choice} is a kind of {e.parent} in Python's exception hierarchy.")
    st.subheader("Why it happens")
    for cause, mids in e.causes:
        st.write(f"- {cause}")
    st.subheader("Misconceptions behind it")
    for m in kb.misconceptions_of(choice):
        with st.expander(m.label):
            st.write(m.description)
            st.write(m.explanation)
            st.write(f"**Fix:** {m.solution}")
            ex = next((x for x in e.examples if x.misconception_id == m.id), None)
            if ex:
                c1, c2 = st.columns(2)
                c1.caption("Incorrect")
                c1.code(ex.bad, language="python")
                c2.caption("Corrected")
                c2.code(ex.good, language="python")


# ---------------------------------------------------------------------- Practice
def _pick_exercise():
    mode = st.session_state.get("practice_mode", "Recommended for me")
    if mode == "Recommended for me":
        return fp.recommend_exercise(profile, kb)
    et = st.session_state.get("practice_error", kb.error_order()[0])
    lvl = st.session_state.get("practice_level", 1)
    pool = [x for x in kb.exercises.values() if x.error_type == et and x.difficulty == lvl]
    return (pool[0] if pool else None), f"You chose {et} at difficulty {lvl}."


def page_practice():
    st.title("Practice and Quizzes")
    st.radio("How should I pick questions?", ["Recommended for me", "Choose myself"], key="practice_mode", horizontal=True)
    if st.session_state.get("practice_mode") == "Choose myself":
        c1, c2 = st.columns(2)
        c1.selectbox("Error category", kb.error_order(), key="practice_error")
        c2.selectbox("Difficulty", [1, 2, 3], key="practice_level")
    ex, why = _pick_exercise()
    if ex is None:
        st.info(why)
        return
    with st.expander("Why this question?", expanded=True):
        st.write(why)
    st.caption(f"{ex.error_type} - difficulty {ex.difficulty} - exercise {ex.id}")
    st.write(f"**{ex.prompt}**")
    st.code(ex.code, language="python")
    order = list(range(len(ex.options)))
    random.Random(f"{ex.id}-{len(profile.seen_exercises)}").shuffle(order)
    pick = st.radio("Your answer", order, format_func=lambda i: ex.options[i], key=f"ans_{ex.id}_{profile.n_events}", index=None)
    if st.button("Check answer"):
        if pick is None:
            st.warning("Choose an answer first.")
        else:
            ok, fb = grade(ex, pick)
            store.log(learner, source="practice", error_type=ex.error_type, misconception=ex.misconception_id,
                      correct=ok, exercise_id=ex.id, difficulty=ex.difficulty)
            st.session_state["practice_result"] = (ok, fb, ex.id)
    res = st.session_state.get("practice_result")
    if res and res[2] == ex.id:
        (st.success if res[0] else st.error)(("Correct. " if res[0] else "Not quite. ") + res[1])
        if not res[0]:
            st.write("The correct answer is: **" + ex.options[ex.answer] + "**")
        if st.button("Next question"):
            st.session_state.pop("practice_result", None)
            st.rerun()


# ----------------------------------------------------------------------- Progress
def page_progress():
    st.title("My Learning Progress")
    if not profile.n_events:
        st.info("Nothing to show yet: complete some practice or diagnose some code first.")
        return
    attempts = sum(v["attempts"] for v in profile.practice.values())
    correct = sum(v["correct"] for v in profile.practice.values())
    c1, c2, c3 = st.columns(3)
    c1.metric("Exercises solved", f"{len(profile.solved_exercises)} / {len(kb.exercises)}")
    c2.metric("Practice accuracy", pct(correct / attempts) if attempts else "n/a")
    c3.metric("Code diagnoses", profile.diagnoses)
    rows = []
    for et in kb.error_order():
        pr = profile.practice.get(et, {})
        rows.append({"Error": et, "Practice attempts": pr.get("attempts", 0),
                     "Accuracy": pct(pr["correct"] / pr["attempts"]) if pr.get("attempts") else "n/a",
                     "Mistake score": round(profile.error_scores.get(et, 0.0), 2)})
    st.subheader("By error category")
    st.dataframe(rows, hide_index=True, use_container_width=True)
    st.subheader("Your misconception fingerprint")
    if profile.misconception_stats:
        data = [{"Misconception": kb.misconceptions[m].label, "Mistakes": s["mistakes"], "Weighted score": round(s["score"], 2),
                 "Recurring": "yes" if m in profile.recurring else "no"}
                for m, s in sorted(profile.misconception_stats.items(), key=lambda kv: -kv[1]["score"]) if m in kb.misconceptions]
        st.dataframe(data, hide_index=True, use_container_width=True)
        st.bar_chart({d["Misconception"]: d["Weighted score"] for d in data})
    else:
        st.write("No misconception-linked mistakes recorded yet.")
    st.subheader("Needs improvement")
    if profile.recurring:
        for m in profile.recurring:
            st.write(f"- **{kb.misconceptions[m].label}**: revisit {kb.concept_chain(m)}.")
    else:
        st.write("No recurring misconception has been detected yet.")
    ex, why = fp.recommend_exercise(profile, kb)
    st.write("**Recommendation:** " + why)
    st.divider()
    ev = store.load(learner)
    import json
    st.download_button("Download my attempt log (JSON)", json.dumps(ev, indent=2), file_name=f"{learner}_log.json")
    if st.button("Prepare OWL export of my fingerprint"):
        out = Path(tempfile.mkdtemp()) / f"{learner}_fingerprint.owl"
        kb.export_learner(learner, profile, out)
        st.session_state["owl_bytes"] = out.read_bytes()
    if st.session_state.get("owl_bytes"):
        st.download_button("Download OWL export", st.session_state["owl_bytes"], file_name=f"{learner}_fingerprint.owl")
    if st.checkbox("I understand that resetting deletes my recorded attempts"):
        if st.button("Reset my data"):
            store.reset(learner)
            st.rerun()


# ------------------------------------------------------------------------- About
def page_about():
    st.title("About the System")
    st.write("**Python Error Detective** is a prototype Intelligent Tutoring System for beginner Python programmers, "
             "built for COM7032M Artificial Intelligence. Knowledge lives in an OWL ontology (created with Owlready2 and "
             "inspectable in Protégé); the interface is Streamlit; no internet or paid service is needed.")
    st.subheader("How the Misconception Fingerprint decides")
    st.markdown(f"""
- Every mistake is logged with its error category and misconception.
- Each later event multiplies the weight of earlier ones by **{fp.DECAY}**, so recent mistakes count more.
- A misconception is **recurring** after **{fp.MIN_REPEATS}+** mistakes with weighted score **>= {fp.RECURRING_THRESHOLD}**.
- Recurring misconception: hints start one level deeper and the explanation is expanded.
- Exercise difficulty follows your last {fp.RECENT_WINDOW} practice answers in that category: below {fp.EASY_BELOW:.0%} easier, {fp.HARD_FROM:.0%} or more harder.
- These are plain rules, not machine learning, and they have not been validated with real learners.
""")
    st.subheader("Known limitations")
    st.markdown("""
- Supports five error categories and 13 misconceptions only.
- NameError, TypeError and IndexError are *predicted* by static rules for common patterns; the code is not run.
- Single-learner, local JSON storage; no accounts or passwords.
- Exercise bank has 15 multiple-choice questions.
""")
    st.caption("Developed by Kamal Subedi | COM7032M Artificial Intelligence")


{"Home": page_home, "Error Detective": page_detective, "Learn Python Errors": page_learn,
 "Practice and Quizzes": page_practice, "My Learning Progress": page_progress, "About the System": page_about}[page]()
