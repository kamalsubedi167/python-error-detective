"""Tutoring logic: turns a diagnosis plus the learner's fingerprint into an explanation."""
from __future__ import annotations

from dataclasses import dataclass, field

from .fingerprint import Profile, explanation_mode, hint_start_level
from .error_detector import Finding


@dataclass
class TutorResponse:
    error_type: str
    error_description: str
    misconception_label: str | None
    explanation: str
    causes: list[str]
    hints: list[str]            # hints in the order they will be revealed
    first_hint_level: int
    solution: str
    example_bad: str | None
    example_good: str | None
    concept: str | None
    rationale: list[str] = field(default_factory=list)


def build_response(kb, finding: Finding, profile: Profile) -> TutorResponse:
    err = kb.errors[finding.error_type]
    mid = finding.misconception_id if finding.misconception_id in kb.misconceptions else None
    rationale: list[str] = []
    if mid is None:
        causes = [c for c, _ in err.causes]
        rationale.append("No specific misconception was matched, so I show the general explanation for this error category.")
        ex = err.examples[0] if err.examples else None
        return TutorResponse(err.name, err.description, None, err.explanation, causes,
                             [], 1, err.solution, ex.bad if ex else None, ex.good if ex else None, None, rationale)
    m = kb.misconceptions[mid]
    level, why = hint_start_level(profile, mid)
    rationale.append(why)
    explanation = m.explanation
    if explanation_mode(profile, mid) == "reinforced":
        explanation = (f"{m.explanation}\n\nBecause this idea keeps causing trouble, here is the underlying concept: "
                       f"{kb.concept_chain(mid)}. {kb.concepts.get(m.concept, '')}")
        rationale.append("The explanation is expanded with the underlying concept because the misconception is recurring.")
    causes = [c for c, mids in err.causes if mid in mids]
    ex = next((e for e in err.examples if e.misconception_id == mid), None)
    hints = [h.text for h in m.hints if h.level >= level]
    return TutorResponse(err.name, err.description, m.label, explanation, causes, hints, level, m.solution,
                         ex.bad if ex else None, ex.good if ex else None, kb.concept_chain(mid), rationale)


def grade(exercise, chosen_original_index: int) -> tuple[bool, str]:
    if chosen_original_index == exercise.answer:
        return True, exercise.feedback_correct
    return False, exercise.feedback_wrong.get(str(chosen_original_index), "That option is not correct.")
