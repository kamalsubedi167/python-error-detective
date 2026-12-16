"""Load the OWL ontology with Owlready2 and expose it as plain Python objects.

All tutoring content (explanations, hints, examples, causes, difficulty,
exercise recommendations) is read from the ontology.  Only the exercise
question wording lives in JSON, and the two are cross-checked at load time.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ONTOLOGY_PATH = ROOT / "ontology" / "python_errors.owl"
EXERCISES_PATH = ROOT / "data" / "exercises.json"


def default_ontology_path() -> Path:
    """Environment override is read at call time so tests and deployments can redirect it."""
    return Path(os.environ.get("PED_ONTOLOGY_PATH", ONTOLOGY_PATH))


class OntologyUnavailable(Exception):
    """Raised when the ontology (or its exercise data) cannot be loaded."""


@dataclass
class Hint:
    level: int
    text: str


@dataclass
class Example:
    id: str
    error_type: str
    misconception_id: str | None
    bad: str
    good: str


@dataclass
class Misconception:
    id: str
    label: str
    description: str
    error_type: str
    concept: str
    prerequisites: list[str]
    difficulty: int
    explanation: str
    solution: str
    hints: list[Hint]
    exercise_ids: list[str]


@dataclass
class ErrorInfo:
    name: str
    description: str
    explanation: str
    solution: str
    difficulty: int
    parent: str | None
    causes: list[tuple[str, list[str]]]  # (cause text, misconception ids)
    examples: list[Example] = field(default_factory=list)


@dataclass
class Exercise:
    id: str
    error_type: str
    misconception_id: str
    difficulty: int
    prompt: str
    code: str
    options: list[str]
    answer: int
    expected_error: str
    feedback_correct: str
    feedback_wrong: dict[str, str]


class KnowledgeBase:
    def __init__(self, ontology_path: Path = ONTOLOGY_PATH, exercises_path: Path = EXERCISES_PATH):
        self.ontology_path = Path(ontology_path)
        self.exercises_path = Path(exercises_path)
        self.errors: dict[str, ErrorInfo] = {}
        self.misconceptions: dict[str, Misconception] = {}
        self.exercises: dict[str, Exercise] = {}
        self.concepts: dict[str, str] = {}
        self._load()

    # ------------------------------------------------------------------ loading
    def _load(self):
        try:
            from owlready2 import World
        except ImportError as exc:  # pragma: no cover
            raise OntologyUnavailable("Owlready2 is not installed (pip install owlready2).") from exc
        if not self.ontology_path.is_file():
            raise OntologyUnavailable(f"Ontology file not found: {self.ontology_path}")
        try:
            self.world = World()
            self.onto = self.world.get_ontology(self.ontology_path.resolve().as_uri()).load()
            self._read_ontology()
            self._read_exercises()
        except OntologyUnavailable:
            raise
        except Exception as exc:
            raise OntologyUnavailable(f"Ontology could not be read: {exc}") from exc

    def _cls(self, name):
        c = self.onto[name]
        if c is None:
            raise OntologyUnavailable(f"Ontology is missing class '{name}'.")
        return c

    def _read_ontology(self):
        o = self.onto
        diff = lambda ind: int(ind.hasDifficulty.difficultyValue) if ind.hasDifficulty else 1  # noqa: E731

        for cpt in self._cls("ProgrammingConcept").instances():
            self.concepts[cpt.name] = cpt.description or ""

        for ind in self._cls("ProgrammingError").instances():
            name = ind.errorName
            cls = ind.is_a[0]
            parent_cls = [p for p in cls.is_a if p is not self._cls("ProgrammingError")]
            parent = parent_cls[0].name if parent_cls else None
            causes = [(c.description, [m.name for m in c.associatedWithMisconception]) for c in ind.hasCause]
            self.errors[name] = ErrorInfo(
                name=name, description=ind.description, explanation=ind.hasExplanation[0].explanationText,
                solution=ind.hasSolution[0].solutionText, difficulty=diff(ind), parent=parent, causes=causes)

        for m in self._cls("Misconception").instances():
            concept = m.involvesConcept
            hints = sorted((Hint(h.hintLevel, h.hintText) for h in m.hasHint), key=lambda h: h.level)
            error_type = None
            for cause in self._cls("CommonCause").instances():
                if m in cause.associatedWithMisconception:
                    error_type = next(e.errorName for e in self._cls("ProgrammingError").instances() if cause in e.hasCause)
            self.misconceptions[m.name] = Misconception(
                id=m.name, label=m.label[0] if m.label else m.name, description=m.description,
                error_type=error_type, concept=concept.name if concept else "",
                prerequisites=[p.name for p in concept.requiresConcept] if concept else [],
                difficulty=diff(m), explanation=m.hasExplanation[0].explanationText,
                solution=m.hasSolution[0].solutionText, hints=hints,
                exercise_ids=sorted(x.exerciseId for x in m.recommendsExercise))

        for ce in self._cls("CodeExample").instances():
            mis = ce.illustratesMisconception
            err = ce.demonstratesError.errorName
            self.errors[err].examples.append(Example(ce.name, err, mis.name if mis else None, ce.codeSnippet, ce.correctedCode))
        for e in self.errors.values():
            e.examples.sort(key=lambda x: x.id)

        if len(self.errors) < 5 or not self.misconceptions:
            raise OntologyUnavailable("Ontology does not contain the expected error categories.")

    def _read_exercises(self):
        try:
            raw = json.loads(self.exercises_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise OntologyUnavailable(f"Exercise data unreadable: {exc}") from exc
        onto_ids = {x.exerciseId: x for x in self._cls("Exercise").instances()}
        for item in raw:
            if item["id"] not in onto_ids:
                raise OntologyUnavailable(f"Exercise {item['id']} is in JSON but not in the ontology.")
            self.exercises[item["id"]] = Exercise(
                id=item["id"], error_type=item["error_type"], misconception_id=item["misconception"],
                difficulty=onto_ids[item["id"]].hasDifficulty.difficultyValue, prompt=item["prompt"], code=item["code"],
                options=item["options"], answer=item["answer"], expected_error=item["expected_error"],
                feedback_correct=item["feedback_correct"], feedback_wrong=item["feedback_wrong"])
        missing = set(onto_ids) - set(self.exercises)
        if missing:
            raise OntologyUnavailable(f"Ontology exercises without question data: {sorted(missing)}")

    # ----------------------------------------------------------------- queries
    def error_order(self) -> list[str]:
        """Default curriculum order: by difficulty, then name."""
        return sorted(self.errors, key=lambda n: (self.errors[n].difficulty, self.errors[n].parent is not None, n))

    def misconceptions_of(self, error_type: str) -> list[Misconception]:
        return sorted((m for m in self.misconceptions.values() if m.error_type == error_type), key=lambda m: m.id)

    def exercises_for(self, misconception_id: str) -> list[Exercise]:
        ids = self.misconceptions[misconception_id].exercise_ids
        return sorted((self.exercises[i] for i in ids), key=lambda x: (x.difficulty, x.id))

    def all_examples(self) -> list[Example]:
        return sorted((x for e in self.errors.values() for x in e.examples), key=lambda x: x.id)

    def concept_chain(self, misconception_id: str) -> str:
        m = self.misconceptions[misconception_id]
        pre = ", ".join(p.replace("Concept_", "") for p in m.prerequisites)
        base = m.concept.replace("Concept_", "")
        return f"{base} (builds on {pre})" if pre else base

    # ----------------------------------------------------------------- reasoning
    def check_consistency(self) -> bool:
        """Run the HermiT reasoner (bundled with Owlready2; needs Java) on a fresh copy."""
        from owlready2 import World, sync_reasoner_hermit, OwlReadyInconsistentOntologyError
        w = World()
        w.get_ontology(self.ontology_path.resolve().as_uri()).load()
        try:
            sync_reasoner_hermit(w, infer_property_values=False)
        except OwlReadyInconsistentOntologyError:
            return False
        return not list(w.inconsistent_classes())

    # ------------------------------------------------------------------- export
    def export_learner(self, name: str, profile, path: Path) -> Path:
        """Write the ontology plus this learner's fingerprint as OWL individuals."""
        from owlready2 import World
        w = World()
        onto = w.get_ontology(self.ontology_path.resolve().as_uri()).load()
        with onto:
            learner = onto["Learner"]("Learner_" + name)
            for mid, stats in sorted(profile.misconception_stats.items()):
                prog = onto["LearningProgress"](f"Progress_{name}_{mid}")
                prog.progressOnMisconception = onto[mid]
                prog.mistakeScore = float(round(stats["score"], 4))
                prog.attemptCount = int(stats["attempts"])
                prog.correctCount = int(stats.get("practice_correct", 0))
                learner.hasProgress.append(prog)
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        onto.save(file=str(path), format="rdfxml")
        return path


def load_kb(ontology_path: Path | None = None, exercises_path: Path | None = None) -> KnowledgeBase:
    return KnowledgeBase(ontology_path or default_ontology_path(), exercises_path or EXERCISES_PATH)
