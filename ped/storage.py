"""Local JSON storage for a learner's real attempts (no network, no database)."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = ROOT / "data" / "learners"
NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


class InvalidLearnerName(ValueError):
    pass


def validate_name(name: str) -> str:
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise InvalidLearnerName("Use 1-32 letters, digits, hyphens or underscores.")
    return name


class LearnerStore:
    def __init__(self, data_dir: Path | None = None):
        self.dir = Path(data_dir or os.environ.get("PED_DATA_DIR", DEFAULT_DATA_DIR))

    def _path(self, name: str) -> Path:
        return self.dir / f"{validate_name(name)}.json"

    def load(self, name: str) -> list[dict]:
        p = self._path(name)
        if not p.exists():
            return []
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            events = data["events"]
            if not isinstance(events, list):
                raise ValueError("events must be a list")
            return events
        except (OSError, ValueError, KeyError, TypeError):
            # Corrupt file: keep it for inspection and start a clean log.
            try:
                p.rename(p.with_suffix(".corrupt"))
            except OSError:
                pass
            return []

    def _save(self, name: str, events: list[dict]) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        p = self._path(name)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps({"learner": name, "events": events}, indent=2), encoding="utf-8")
        os.replace(tmp, p)

    def log(self, name: str, *, source: str, error_type: str | None, misconception: str | None,
            correct: bool, exercise_id: str | None = None, difficulty: int | None = None) -> dict:
        if source not in ("detective", "practice"):
            raise ValueError("source must be 'detective' or 'practice'")
        events = self.load(name)
        event = dict(ts=datetime.now(timezone.utc).isoformat(timespec="seconds"), source=source,
                     error_type=error_type, misconception=misconception, correct=bool(correct),
                     exercise_id=exercise_id, difficulty=difficulty)
        events.append(event)
        self._save(name, events)
        return event

    def reset(self, name: str) -> None:
        p = self._path(name)
        if p.exists():
            p.unlink()
