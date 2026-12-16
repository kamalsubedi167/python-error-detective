"""The Misconception Fingerprint.

A transparent, rule-based learner model.  Nothing here is machine learning:
every number shown to the learner can be recomputed by hand from the event log.

Parameters (all visible on the About page):
  DECAY               each later event multiplies the weight of earlier events by 0.85
  RECURRING_THRESHOLD a misconception is "recurring" if it has >= MIN_REPEATS mistakes
                      and a weighted score >= 1.25
  EASY_BELOW / HARD_FROM  recent practice accuracy thresholds that move exercise difficulty
"""
from __future__ import annotations

from dataclasses import dataclass, field

DECAY = 0.85
RECURRING_THRESHOLD = 1.25
MIN_REPEATS = 2
RECENT_WINDOW = 5
EASY_BELOW = 0.5
HARD_FROM = 0.8


@dataclass
class Profile:
    n_events: int = 0
    misconception_stats: dict = field(default_factory=dict)  # id -> {score, mistakes, attempts, practice_correct}
    error_scores: dict = field(default_factory=dict)  # error type -> weighted mistake score
    practice: dict = field(default_factory=dict)  # error type -> {attempts, correct, recent_accuracy}
    recurring: list = field(default_factory=list)  # misconception ids, strongest first
    solved_exercises: set = field(default_factory=set)
    seen_exercises: set = field(default_factory=set)
    diagnoses: int = 0


def build_profile(events: list[dict]) -> Profile:
    p = Profile(n_events=len(events))
    n = len(events)
    recent: dict[str, list[bool]] = {}
    for i, ev in enumerate(events):
        w = DECAY ** (n - 1 - i)
        et, mid, ok = ev.get("error_type"), ev.get("misconception"), bool(ev.get("correct"))
        if ev.get("source") == "detective":
            p.diagnoses += 1
        if ev.get("source") == "practice":
            if et:
                st = p.practice.setdefault(et, {"attempts": 0, "correct": 0, "recent_accuracy": None})
                st["attempts"] += 1
                st["correct"] += int(ok)
                recent.setdefault(et, []).append(ok)
            if ev.get("exercise_id"):
                p.seen_exercises.add(ev["exercise_id"])
                if ok:
                    p.solved_exercises.add(ev["exercise_id"])
        if mid:
            st = p.misconception_stats.setdefault(mid, {"score": 0.0, "mistakes": 0, "attempts": 0, "practice_correct": 0})
            st["attempts"] += 1
            if not ok:
                st["score"] += w
                st["mistakes"] += 1
            elif ev.get("source") == "practice":
                st["practice_correct"] += 1
        if not ok and et:
            p.error_scores[et] = p.error_scores.get(et, 0.0) + w
    for et, flags in recent.items():
        window = flags[-RECENT_WINDOW:]
        p.practice[et]["recent_accuracy"] = sum(window) / len(window)
    p.recurring = sorted((m for m, s in p.misconception_stats.items()
                          if s["mistakes"] >= MIN_REPEATS and s["score"] >= RECURRING_THRESHOLD),
                         key=lambda m: -p.misconception_stats[m]["score"])
    return p


def is_recurring(profile: Profile, mid: str | None) -> bool:
    return bool(mid) and mid in profile.recurring


def hint_start_level(profile: Profile, mid: str | None) -> tuple[int, str]:
    """Return (first hint level to show, reason)."""
    if is_recurring(profile, mid):
        s = profile.misconception_stats[mid]
        return 2, (f"This is a recurring misconception ({s['mistakes']} mistakes, weighted score "
                   f"{s['score']:.2f} >= {RECURRING_THRESHOLD}), so I skip the broad nudge and start with a more specific hint.")
    return 1, "No recurring pattern is recorded for this misconception, so hints start with a gentle conceptual nudge."


def explanation_mode(profile: Profile, mid: str | None) -> str:
    return "reinforced" if is_recurring(profile, mid) else "standard"


def learning_order(profile: Profile, kb) -> list[tuple[str, str]]:
    base = kb.error_order()
    scored = [e for e in sorted(profile.error_scores, key=lambda e: -profile.error_scores[e]) if e in base]
    out = []
    for e in scored:
        out.append((e, f"Moved up: weighted mistake score {profile.error_scores[e]:.2f} from your recorded attempts."))
    for e in base:
        if e not in scored:
            out.append((e, f"Default curriculum position (difficulty {kb.errors[e].difficulty}); no mistakes recorded yet."))
    return out


def _desired_difficulty(profile: Profile, error_type: str) -> tuple[int, str]:
    acc = profile.practice.get(error_type, {}).get("recent_accuracy")
    if acc is None:
        return 1, f"You have no practice history on {error_type}, so I start at difficulty 1."
    if acc < EASY_BELOW:
        return 1, f"Your recent practice accuracy on {error_type} is {acc:.0%} (< {EASY_BELOW:.0%}), so I choose the easiest unsolved exercise."
    if acc < HARD_FROM:
        return 2, f"Your recent practice accuracy on {error_type} is {acc:.0%}, so I choose a medium-difficulty exercise."
    return 3, f"Your recent practice accuracy on {error_type} is {acc:.0%} (>= {HARD_FROM:.0%}), so I raise the difficulty."


def recommend_exercise(profile: Profile, kb):
    """Return (Exercise | None, rationale text)."""
    ranked = sorted(profile.misconception_stats, key=lambda m: -profile.misconception_stats[m]["score"])
    for mid in ranked:
        st = profile.misconception_stats[mid]
        if st["score"] <= 0 or mid not in kb.misconceptions:
            continue
        m = kb.misconceptions[mid]
        todo = [x for x in kb.exercises_for(mid) if x.id not in profile.solved_exercises]
        if not todo:
            continue
        want, why_diff = _desired_difficulty(profile, m.error_type)
        pick = sorted(todo, key=lambda x: (abs(x.difficulty - want), x.id))[0]
        # The bank is small, so the wanted difficulty may not exist for this misconception: say what was actually chosen.
        note = "" if pick.difficulty == want else f" The closest unsolved question for this misconception is at difficulty {pick.difficulty}."
        reason = (f"Your recorded mistakes linked to '{m.label}' have a weighted score of {st['score']:.2f} "
                  f"({st['mistakes']} mistake{'s' if st['mistakes'] != 1 else ''}), the highest among unfinished topics. "
                  f"{why_diff}{note} Concept: {kb.concept_chain(mid)}.")
        return pick, reason
    unseen = [x for x in sorted(kb.exercises.values(), key=lambda x: (kb.errors[x.error_type].difficulty, x.difficulty, x.id))
              if x.id not in profile.solved_exercises]
    if unseen:
        x = unseen[0]
        return x, ("No mistakes are recorded against an unfinished topic, so I follow the default curriculum "
                   f"(easier categories first): next is a {x.error_type} exercise at difficulty {x.difficulty}.")
    return None, "You have solved every exercise in the bank. Try the Error Detective with your own code."
