"""Evaluate the raw masked policy and game search on the same tactical suite."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import torch

from siam.engine import az, proof, rules
from siam.engine.game import position
from siam.evaluation import arena
from siam.evaluation.puzzles import DEPTHS, canonical, make_case


def read_cases(paths, verify=False):
    """Check reachability, uniqueness and legal answers before any inference."""
    seen = set()
    for path in paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            case = json.loads(line)
            board, legal, winner = position(case["moves"])
            if len(case["moves"]) % 2:
                board = rules.swap_colours(board)
            key = canonical(board)
            if (winner is not None or rules.to_str(board) != case["board"] or key in seen
                    or case["kind"] not in ("attack", "defence") or case["depth"] not in DEPTHS
                    or len(legal) != case["legal"] or not set(case["answers"]) < set(legal)
                    or not case["answers"]):
                raise ValueError(f"Invalid or duplicate puzzle in {path}: {case['board']}")
            for picks in case.get("picks", {}).values():
                if len(picks) != 4 or not set(picks).issubset(legal):
                    raise ValueError(f"Invalid recorded picks for {case['board']}")
            seen.add(key)
            if verify:
                expected = make_case(board, case["kind"], case["depth"])
                if not expected or expected["answers"] != case["answers"]:
                    raise ValueError(f"Incorrect solution set for {case['board']}")
            yield case


def choose(net, boards, simulations):
    legal = [rules.moves(b, 0, 5, az.GEO) for b in boards]
    if simulations == 0:
        policies, _ = az.evaluate(net, boards, "cpu")
        return [max(moves, key=lambda pair: p[az.action(pair[0])])[0]
                for moves, p in zip(legal, policies)]
    roots = az.search(net, boards, "cpu", simulations, np.random.default_rng(0), noise=False)
    return [moves[root.n.argmax()][0] for moves, root in zip(legal, roots)]


def run(net, cases, budgets, batch):
    for start in range(0, len(cases), batch):
        chunk = cases[start:start+batch]
        boards = [rules.from_str(case["board"]) for case in chunk]
        for budget in budgets:
            labels = choose(net, boards, budget)
            for case, label in zip(chunk, labels):
                yield dict(board=case["board"], simulations=budget, move=label,
                           hit=label in case["answers"])


def summary(cases, predictions):
    """Report the numerator as well as the denominator for every depth."""
    totals, hits = Counter(), Counter()
    for case, label in zip(cases, predictions, strict=True):
        key = (case["kind"], case["depth"])
        totals[key] += 1
        hits[key] += int(label in case["answers"])
    return " ".join(f"{kind[0].upper()}{depth}={hits[kind, depth]}/{totals[kind, depth]}"
                    for kind, depth in sorted(totals))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", nargs="+", type=Path, required=True)
    parser.add_argument("--models", nargs="+", type=Path, help="Omit to summarize the recorded picks")
    parser.add_argument("--budgets", nargs="+", type=int, choices=[0, 32, 128, 512], default=[0, 32, 128, 512])
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--verify", action="store_true", help="Recompute all labels using the benchmark library")
    args = parser.parse_args()
    if args.batch < 1 or len(set(args.budgets)) != len(args.budgets):
        parser.error("Expected a positive batch size and distinct budgets")
    torch.set_num_threads(1)
    cases = list(read_cases(args.cases, args.verify))
    if not cases:
        parser.error("No cases to evaluate")
    if not args.models:
        if not cases[0].get("picks"):
            parser.error("Supply --models for puzzles without recorded picks")
        for step in cases[0]["picks"]:
            for index, budget in enumerate((0, 32, 128, 512)):
                if budget in args.budgets:
                    labels = (case["picks"][step][index] for case in cases)
                    print(step, budget, summary(cases, labels))
        return
    print(f"{len(cases)} puzzles, native solver: {bool(proof.NATIVE)}", file=sys.stderr)
    for path in args.models:
        raw = path.read_bytes()
        model, step = arena.decode(raw)
        digest = hashlib.sha256(raw).hexdigest()
        predictions = {budget: [] for budget in args.budgets}
        for result in run(model, cases, args.budgets, args.batch):
            predictions[result["simulations"]].append(result["move"])
            print(json.dumps(dict(iteration=step, sha256=digest, native=bool(proof.NATIVE),
                                  **result), separators=(",", ":")), flush=True)
        for budget, labels in predictions.items():
            print(step, budget, summary(cases, labels), file=sys.stderr)


if __name__ == "__main__":
    main()
