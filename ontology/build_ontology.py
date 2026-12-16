"""Generate ontology/python_errors.owl (RDF/XML) with Owlready2.

Run:  python ontology/build_ontology.py
The produced file opens in Protégé (File > Open) and is what the Streamlit
application loads at run time.  Re-running regenerates the file deterministically.
"""
import json
import sys
import types as pytypes
from pathlib import Path

from owlready2 import (AllDisjoint, DataProperty, FunctionalProperty, ObjectProperty,
                       Thing, get_ontology, World)

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from knowledge_data import (CAUSES, CONCEPT_PREREQS, CONCEPTS, DIFFICULTY, ERRORS,  # noqa: E402
                            MISCONCEPTIONS)

IRI = "http://www.semanticweb.org/pythonerrordetective/ontologies/2026/python-error-detective#"
OUT = ROOT / "python_errors.owl"


def build(out_path: Path = OUT) -> Path:
    world = World()
    onto = world.get_ontology(IRI)
    with onto:
        # ------------------------------------------------------------ classes
        class ProgrammingError(Thing): pass
        class ProgrammingConcept(Thing): pass
        class CommonCause(Thing): pass
        class Misconception(Thing): pass
        class Explanation(Thing): pass
        class Hint(Thing): pass
        class Solution(Thing): pass
        class CodeExample(Thing): pass
        class Exercise(Thing): pass
        class Learner(Thing): pass
        class LearningProgress(Thing): pass
        class DifficultyLevel(Thing): pass

        # Error categories.  Class names intentionally equal Python's exception
        # names; they are created dynamically so they do not shadow builtins here.
        err_cls = {}
        for name in ("SyntaxError", "NameError", "TypeError", "IndexError"):
            err_cls[name] = pytypes.new_class(name, (ProgrammingError,))
        err_cls["IndentationError"] = pytypes.new_class("IndentationError", (err_cls["SyntaxError"],))

        AllDisjoint([err_cls[n] for n in ("SyntaxError", "NameError", "TypeError", "IndexError")])
        AllDisjoint([ProgrammingError, ProgrammingConcept, CommonCause, Misconception, Explanation,
                     Hint, Solution, CodeExample, Exercise, Learner, LearningProgress, DifficultyLevel])

        onto.metadata.label.append("Python Error Detective ontology")
        onto.metadata.comment.append("Domain ontology for diagnosing and explaining five categories of beginner "
                                     "Python errors. Created for COM7032M (York St John University), 2026.")
        ProgrammingError.comment = ["A category of Python error. One representative individual (Err_*) per category "
                                    "carries its description, causes, explanation, examples and solution."]
        err_cls["IndentationError"].comment = ["Modelled as a subclass of SyntaxError, as in Python's own exception hierarchy."]
        Misconception.comment = ["A belief that explains why a learner makes a mistake. Hints, solutions and exercises "
                                 "attach here so tutoring can adapt to the belief, not just the error."]
        CommonCause.comment = ["An observable trigger in code (e.g. missing colon) linked to one or more misconceptions."]
        Learner.comment = ["Schema for exporting a learner's fingerprint; runtime learner data is kept in JSON."]

        # ----------------------------------------------------- object properties
        class hasCause(ObjectProperty):
            domain = [ProgrammingError]; range = [CommonCause]
        class associatedWithMisconception(ObjectProperty):
            domain = [CommonCause]; range = [Misconception]
        class involvesConcept(ObjectProperty, FunctionalProperty):
            domain = [Misconception]; range = [ProgrammingConcept]
        class requiresConcept(ObjectProperty):
            domain = [ProgrammingConcept]; range = [ProgrammingConcept]
        class hasExplanation(ObjectProperty):
            domain = [ProgrammingError | Misconception]; range = [Explanation]
        class hasHint(ObjectProperty):
            domain = [Misconception]; range = [Hint]
        class hasSolution(ObjectProperty):
            domain = [ProgrammingError | Misconception]; range = [Solution]
        class hasExample(ObjectProperty):
            domain = [ProgrammingError]; range = [CodeExample]
        class demonstratesError(ObjectProperty, FunctionalProperty):
            domain = [CodeExample]; range = [ProgrammingError]
            inverse_property = hasExample
        class illustratesMisconception(ObjectProperty, FunctionalProperty):
            domain = [CodeExample]; range = [Misconception]
        class recommendsExercise(ObjectProperty):
            domain = [Misconception]; range = [Exercise]
        class hasDifficulty(ObjectProperty, FunctionalProperty):
            domain = [ProgrammingError | Misconception | Exercise]; range = [DifficultyLevel]
        class hasProgress(ObjectProperty):
            domain = [Learner]; range = [LearningProgress]
        class progressOnMisconception(ObjectProperty, FunctionalProperty):
            domain = [LearningProgress]; range = [Misconception]

        # -------------------------------------------------------- data properties
        class errorName(DataProperty, FunctionalProperty):
            domain = [ProgrammingError]; range = [str]
        class description(DataProperty, FunctionalProperty):
            domain = [ProgrammingError | CommonCause | Misconception | ProgrammingConcept]; range = [str]
        class explanationText(DataProperty, FunctionalProperty):
            domain = [Explanation]; range = [str]
        class hintText(DataProperty, FunctionalProperty):
            domain = [Hint]; range = [str]
        class hintLevel(DataProperty, FunctionalProperty):
            domain = [Hint]; range = [int]
        class solutionText(DataProperty, FunctionalProperty):
            domain = [Solution]; range = [str]
        class codeSnippet(DataProperty, FunctionalProperty):
            domain = [CodeExample]; range = [str]
        class correctedCode(DataProperty, FunctionalProperty):
            domain = [CodeExample]; range = [str]
        class exerciseId(DataProperty, FunctionalProperty):
            domain = [Exercise]; range = [str]
        class difficultyValue(DataProperty, FunctionalProperty):
            domain = [DifficultyLevel]; range = [int]
        class attemptCount(DataProperty, FunctionalProperty):
            domain = [LearningProgress]; range = [int]
        class correctCount(DataProperty, FunctionalProperty):
            domain = [LearningProgress]; range = [int]
        class mistakeScore(DataProperty, FunctionalProperty):
            domain = [LearningProgress]; range = [float]

        # ------------------------------------------------------------ individuals
        levels = {}
        for lname, val in DIFFICULTY.items():
            lv = DifficultyLevel(lname); lv.difficultyValue = val; lv.label = [lname]
            levels[lname] = lv

        concepts = {}
        for cid, desc in CONCEPTS.items():
            c = ProgrammingConcept(cid); c.description = desc
            c.label = [cid.replace("Concept_", "")]
            concepts[cid] = c
        for cid, pre in CONCEPT_PREREQS:
            concepts[cid].requiresConcept.append(concepts[pre])

        errors = {}
        for ename, d in ERRORS.items():
            e = err_cls[ename]("Err_" + ename)
            e.errorName = ename; e.description = d["description"]; e.hasDifficulty = levels[d["difficulty"]]
            e.label = [ename]
            ex = Explanation("Expl_" + ename); ex.explanationText = d["explanation"]
            e.hasExplanation.append(ex)
            sol = Solution("Sol_" + ename); sol.solutionText = d["solution"]
            e.hasSolution.append(sol)
            errors[ename] = e

        miscs = {}
        for mid, d in MISCONCEPTIONS.items():
            m = Misconception(mid); m.label = [d["label"]]; m.description = d["description"]
            m.involvesConcept = concepts[d["concept"]]; m.hasDifficulty = levels[d["difficulty"]]
            ex = Explanation("Expl_" + mid); ex.explanationText = d["explanation"]; m.hasExplanation.append(ex)
            sol = Solution("Sol_" + mid); sol.solutionText = d["solution"]; m.hasSolution.append(sol)
            for lvl, text in enumerate(d["hints"], start=1):
                h = Hint(f"Hint_{mid}_{lvl}"); h.hintText = text; h.hintLevel = lvl
                m.hasHint.append(h)
            ce = d["example"]
            c = CodeExample(ce["id"]); c.codeSnippet = ce["bad"]; c.correctedCode = ce["good"]
            c.demonstratesError = errors[d["error"]]; c.illustratesMisconception = m
            miscs[mid] = m

        for cid, (ename, desc, mids) in CAUSES.items():
            c = CommonCause(cid); c.description = desc
            errors[ename].hasCause.append(c)
            for mid in mids:
                c.associatedWithMisconception.append(miscs[mid])

        exercises = json.loads((ROOT.parent / "data" / "exercises.json").read_text(encoding="utf-8"))
        for item in exercises:
            x = Exercise("Ex_" + item["id"]); x.exerciseId = item["id"]
            x.hasDifficulty = levels[{1: "Beginner", 2: "Intermediate", 3: "Advanced"}[item["difficulty"]]]
            miscs[item["misconception"]].recommendsExercise.append(x)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    onto.save(file=str(out_path), format="rdfxml")
    return out_path


if __name__ == "__main__":
    path = build()
    print(f"wrote {path} ({path.stat().st_size} bytes)")
