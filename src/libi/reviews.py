"""Append-only review events and the evidence computed from them.

Events store what a reader typed. Whether it was right is worked out here, so
the matching rule can change without touching the evidence.
"""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

from jsonschema import Draft202012Validator, FormatChecker

from .drafts import iter_submissions
from .ingest import load_json
from .inventory import Target, index_inventory, load_inventory
from .scoring import harmonic
from .tamil import normalize

LOG = Path("data/ingest/reviews/events.jsonl")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def append_events(events: Iterable[dict[str, Any]], *, root: Path) -> dict[str, int]:
    """Validate everything first, then append. Existing lines are never changed."""
    validator = Draft202012Validator(
        load_json(root / "schemas" / "review-event.schema.json"), format_checker=FormatChecker()
    )
    log = root / LOG
    stored = {event["event_id"]: event for event in read_jsonl(log)}
    assets = {record["asset"]["sha256"] for _, record in iter_submissions(root)}
    fresh, repeated = [], 0
    for event in events:
        label = event.get("event_id", "<no id>")
        errors = [error.message for error in validator.iter_errors(event)]
        if errors:
            raise ValueError(f"event {label}: {'; '.join(errors)}")
        if event["asset_sha256"] not in assets:
            raise ValueError(f"event {label} refers to a glyph that is not in this workspace")
        if label in stored:
            if stored[label] != event:
                raise ValueError(f"event {label} is already logged with different content")
            repeated += 1
            continue
        stored[label] = event
        fresh.append(event)
    if fresh:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8", newline="\n") as handle:
            for event in fresh:
                handle.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
    return {"added": len(fresh), "already_logged": repeated}


def is_correct(target: Target, script: str, response: str) -> bool:
    """Tamil must match exactly. Latin accepts the strict key or a listed alias.

    Latin matching ignores case because readers do not type the strict L/l, N/n
    and R/r contrast. Those contrasts are tested by the Tamil reading only.
    """
    if script == "tamil":
        return normalize(response) == normalize(target.tamil)
    accepted = {target.ascii_strict, *target.tanglish_common.split("/")}
    return response.strip().casefold() in {item.strip().casefold() for item in accepted}


def wilson_lower(successes: int, trials: int, z: float = 1.96) -> float:
    """Lower end of the 95% Wilson interval; keeps 1/1 from beating 9/10."""
    if not trials:
        return 0.0
    rate = successes / trials
    centre = rate + z * z / (2 * trials)
    margin = z * math.sqrt(rate * (1 - rate) / trials + z * z / (4 * trials * trials))
    return max(0.0, (centre - margin) / (1 + z * z / trials))


def _mean(values: list[int]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def _pareto(rows: list[dict[str, Any]]) -> None:
    def axes(row):
        return row["tamil"]["lower"], row["latin"]["lower"], row["style_fidelity"] or 0

    for row in rows:
        mine = axes(row)
        row["pareto"] = row["rankable"] and not any(
            other["rankable"]
            and all(a >= b for a, b in zip(axes(other), mine))
            and axes(other) != mine
            for other in rows
            if other["target_id"] == row["target_id"]
        )


def rank(*, root: Path, min_readers: int = 5) -> dict[str, Any]:
    """Summarise evidence per glyph. Ranks attention; does not accept glyphs."""
    targets = index_inventory(load_inventory(root / "data" / "inventory" / "tamil_247.csv"))
    by_asset = defaultdict(list)
    for event in sorted(read_jsonl(root / LOG), key=lambda e: e["created_at"]):
        by_asset[event["asset_sha256"]].append(event)

    rows, confusions = [], Counter()
    for _, record in iter_submissions(root):
        target = targets[record["target_id"]]
        creator = record["provenance"]["creator"].strip().casefold()
        first: dict[tuple[str, str], dict[str, Any]] = {}
        latest_rating: dict[str, dict[str, Any]] = {}
        decision = None
        for event in by_asset[record["asset"]["sha256"]]:
            reviewer = event["reviewer"]["id"].strip().casefold()
            if event["kind"] == "reading":
                # Creators know the answer, and a second look is no longer a cold read.
                literate = event["reviewer"].get(f"reads_{event['script']}", True)
                if reviewer != creator and literate:
                    first.setdefault((reviewer, event["script"]), event)
            elif event["kind"] == "rating":
                latest_rating[reviewer] = event
            else:
                decision = event["decision"]
        row: dict[str, Any] = {
            "submission_id": record["submission_id"],
            "target_id": target.target_id,
            "target_tamil": target.tamil,
            "target_latin": target.ascii_strict,
        }
        for script in ("tamil", "latin"):
            readings = [event for (_, kind), event in first.items() if kind == script]
            right = sum(is_correct(target, script, event["response"]) for event in readings)
            row[script] = {
                "correct": right,
                "readers": len(readings),
                "lower": round(wilson_lower(right, len(readings)), 3),
            }
            for event in readings:
                if not is_correct(target, script, event["response"]):
                    answer = event["response"].strip()
                    answer = normalize(answer) if script == "tamil" else answer.casefold()
                    confusions[(target.target_id, target.tamil, script, answer)] += 1
        ratings = list(latest_rating.values())
        row["dual_lower"] = round(harmonic(row["tamil"]["lower"], row["latin"]["lower"]), 3)
        row["style_fidelity"] = _mean([r["style_fidelity"] for r in ratings])
        row["stroke_naturalness"] = _mean([r["stroke_naturalness"] for r in ratings])
        row["latest_decision"] = decision
        row["rankable"] = min(row["tamil"]["readers"], row["latin"]["readers"]) >= min_readers
        rows.append(row)
    _pareto(rows)
    rows.sort(key=lambda row: (not row["rankable"], -row["dual_lower"], row["submission_id"]))
    return {
        "min_readers": min_readers,
        "glyphs": rows,
        "confusions": [
            {"target_id": key[0], "target_tamil": key[1], "script": key[2], "read_as": key[3], "count": count}
            for key, count in sorted(confusions.items(), key=lambda item: (-item[1], item[0]))
        ],
    }
