"""Count Tamil-247 units in running Tamil and choose the pilot set.

Counts come from the Tamil word list in ``wordfreq`` (Wikipedia, web
and Twitter text). Selection is an exact integer programme: the most frequent set that
still meets every coverage rule. The result is deterministic.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from importlib.metadata import version
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from libi.inventory import load_inventory  # noqa: E402
from libi.tamil import PULLI, SIGNS, VOWELS, decompose, normalize, split_units  # noqa: E402

CONSONANT_PAIRS = [("ல", "ள"), ("ர", "ற"), ("ந", "ன"), ("ன", "ண"), ("ல", "ழ"), ("ள", "ழ")]
LENGTH_PAIRS = [("அ", "ஆ"), ("இ", "ஈ"), ("உ", "ஊ"), ("எ", "ஏ"), ("ஒ", "ஓ")]
SEEDS = ["லி"]


def count_units() -> tuple[dict[str, float], dict[str, int], float]:
    import wordfreq

    weight, words, other = defaultdict(float), defaultdict(int), 0.0
    known = {normalize(t.tamil) for t in load_inventory(ROOT / "data/inventory/tamil_247.csv")}
    for word, frequency in wordfreq.get_frequency_dict("ta", wordlist="best").items():
        if not re.fullmatch(r"[\u0b80-\u0bff]+", normalize(word)):
            continue
        units = split_units(word)
        for unit in units:
            if unit in known:
                weight[unit] += frequency
            else:
                other += frequency
        for unit in set(units) & known:
            words[unit] += 1
    return weight, words, other


def choose(
    units: list[str], share: np.ndarray, size: int, pure: tuple[int, int], usable: np.ndarray
) -> list[int]:
    index = {unit: i for i, unit in enumerate(units)}
    parts = [decompose(unit) for unit in units]
    pairs: list[tuple[int, int]] = []
    groups: list[list[int]] = []

    def need_pair(options):
        start = len(pairs)
        pairs.extend(options)
        groups.append(list(range(start, len(pairs))))

    for a, b in CONSONANT_PAIRS:
        need_pair([(index[a + sign], index[b + sign]) for sign in (*SIGNS, PULLI)])
    consonants = sorted({p["base_consonant"] for p in parts if p["base_consonant"]})
    for short, long in LENGTH_PAIRS:
        s, l = SIGNS[VOWELS.index(short)], SIGNS[VOWELS.index(long)]
        need_pair([(index[c + s], index[c + l]) for c in consonants])

    n, m = len(units), len(pairs)
    rows, low, high = [], [], []

    def rule(entries, minimum, maximum=np.inf):
        row = np.zeros(n + m)
        for position, value in entries:
            row[position] = value
        rows.append(row)
        low.append(minimum)
        high.append(maximum)

    rule([(i, 1) for i in range(n)], size, size)
    for vowel in VOWELS:
        rule([(i, 1) for i, p in enumerate(parts) if p["vowel"] == vowel and p["base_consonant"]], 1)
    for consonant in consonants:
        rule([(i, 1) for i, p in enumerate(parts) if p["base_consonant"] == consonant], 1)
    rule([(i, 1) for i, p in enumerate(parts) if p["vowel_mark"] == PULLI], *pure)
    for seed in SEEDS:
        rule([(index[seed], 1)], 1)
    for k, (a, b) in enumerate(pairs):
        rule([(n + k, 1), (a, -1)], -np.inf, 0)
        rule([(n + k, 1), (b, -1)], -np.inf, 0)
    for group in groups:
        rule([(n + k, 1) for k in group], 1)

    cost = np.concatenate([-share, np.zeros(m)])
    result = milp(
        cost,
        constraints=LinearConstraint(np.array(rows), low, high),
        integrality=np.ones(n + m),
        bounds=Bounds(0, np.concatenate([usable.astype(float), np.ones(m)])),
        options={"mip_rel_gap": 0},
    )
    if not result.success:
        raise SystemExit(f"no pilot of {size} targets meets every rule: {result.message}")
    return [i for i in range(n) if result.x[i] > 0.5]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=36)
    parser.add_argument("--pure-consonants", type=int, nargs=2, default=(6, 10), metavar=("MIN", "MAX"))
    parser.add_argument("--min-word-types", type=int, default=10, help="skip units that are barely used")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data" / "inventory")
    args = parser.parse_args()

    targets = load_inventory(ROOT / "data/inventory/tamil_247.csv")
    units = [normalize(target.tamil) for target in targets]
    weight, words, other = count_units()
    total = sum(weight.values())
    share = np.array([weight[unit] / total for unit in units])
    order = sorted(range(len(units)), key=lambda i: (-share[i], i))
    ranks = {i: position for position, i in enumerate(order, start=1)}
    usable = np.array([words[unit] >= args.min_word_types for unit in units])
    chosen = choose(units, share, args.size, tuple(args.pure_consonants), usable)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    with (args.output_dir / "tamil_247_frequency.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["target_id", "tamil", "ascii_strict", "rank", "share", "word_types", "pilot"])
        for i in order:
            target = targets[i]
            writer.writerow(
                [target.target_id, target.tamil, target.ascii_strict, ranks[i],
                 f"{share[i]:.6f}", words[units[i]], int(i in chosen)]
            )
    ordered = sorted(chosen, key=lambda i: ranks[i])
    summary = {
        "schema_version": "1.0",
        "source": f"wordfreq {version('wordfreq')}, Tamil word list",
        "size": len(chosen),
        "share_of_running_text": round(float(share[chosen].sum()), 4),
        "best_possible_share_at_this_size": round(float(share[order[: len(chosen)]].sum()), 4),
        "grantha_and_other_units_share": round(other / (total + other), 4),
        "rules": {
            "vowels_covered": len(VOWELS),
            "consonants_covered": 18,
            "pure_consonants_range": list(args.pure_consonants),
            "minimum_word_types": args.min_word_types,
            "consonant_pairs": ["/".join(pair) for pair in CONSONANT_PAIRS],
            "length_pairs": ["/".join(pair) for pair in LENGTH_PAIRS],
            "seeds": SEEDS,
        },
        "targets": [
            {"target_id": targets[i].target_id, "tamil": targets[i].tamil,
             "latin": targets[i].ascii_strict, "rank": ranks[i]}
            for i in ordered
        ],
    }
    (args.output_dir / "pilot-01.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in summary.items() if k != "targets"}, ensure_ascii=False, indent=2))
    print(" ".join(f"{targets[i].tamil}({ranks[i]})" for i in ordered))


if __name__ == "__main__":
    main()
