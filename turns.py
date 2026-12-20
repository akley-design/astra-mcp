"""Offline per-turn accounting from Codex response records. No transcript export."""

import json
from collections import Counter, defaultdict

KEYS = ("input_tokens", "cached_input_tokens", "output_tokens", "total_tokens")


def counters(row):
    if not isinstance(row, dict) or any(
        type(row.get(k)) is not int or row[k] < 0 for k in KEYS
    ):
        raise ValueError("invalid counters")
    if (
        row["cached_input_tokens"] > row["input_tokens"]
        or row["input_tokens"] + row["output_tokens"] != row["total_tokens"]
    ):
        raise ValueError("inconsistent counters")
    return Counter({k: row[k] for k in KEYS})


def collect(files):
    groups = defaultdict(list)
    done = set()
    bad = set()
    models = {}
    responses = {}
    issues = Counter()
    for path in files:
        try:
            with path.open("rb") as stream:
                for raw in stream:
                    if not any(
                        t in raw
                        for t in (
                            b'"token_usage_record"',
                            b'"task_complete"',
                            b'"turn_context"',
                        )
                    ):
                        continue
                    try:
                        item = json.loads(raw)
                    except (ValueError, UnicodeError):
                        issues["bad_json"] += 1
                        continue
                    if not isinstance(item, dict) or not isinstance(
                        item.get("payload"), dict
                    ):
                        continue
                    v = item["payload"]
                    turn = v.get("turn_id")
                    if not turn:
                        continue
                    kind = item.get("type")
                    if kind == "event_msg" and v.get("type") == "task_complete":
                        done.add(turn)
                    elif kind == "turn_context" and v.get("model"):
                        models[turn] = v["model"]
                    elif kind == "token_usage_record":
                        rid = v.get("response_id")
                        try:
                            u = counters(v.get("usage"))
                            total = counters(v.get("turn_token_usage"))
                        except ValueError:
                            bad.add(turn)
                            continue
                        if not rid:
                            bad.add(turn)
                            continue
                        record = (turn, u, total)
                        if rid in responses:
                            if responses[rid] != record:
                                bad.update((turn, responses[rid][0]))
                            else:
                                issues["duplicates"] += 1
                            continue
                        responses[rid] = record
                        groups[turn].append((v.get("model"), u, total))
        except OSError:
            issues["unreadable_files"] += 1
    rows = []
    for turn, calls in groups.items():
        if turn not in done or turn in bad:
            continue
        running = Counter()
        for _, usage, total in calls:
            running.update(usage)
            if running != total:
                bad.add(turn)
                break
        else:
            names = {m or models.get(turn, "unknown") for m, _, _ in calls}
            model = next(iter(names)) if len(names) == 1 else "mixed"
            rows.append((model, len(calls), calls[0][1], running))
    issues["incomplete_or_unverified"] = len(done | set(groups) | bad) - len(rows)
    return rows, issues


def report(files):
    rows, issues = collect(files)
    print(
        "Verified completed turns | calls | input | cached subset | output | first input | model"
    )
    for model, n, first, total in rows:
        print(
            f"{n:6} {total['input_tokens']:12,} {total['cached_input_tokens']:12,} {total['output_tokens']:9,} {first['input_tokens']:10,} {model}"
        )
    print("Verified:", len(rows), dict(issues))
    for model in sorted({r[0] for r in rows}):
        subset = [r for r in rows if r[0] == model]
        total = sum((r[3] for r in subset), Counter())
        print(
            model,
            "calls",
            sum(r[1] for r in subset),
            "uncached input",
            total["input_tokens"] - total["cached_input_tokens"],
            "output",
            total["output_tokens"],
            "single-call turns",
            sum(r[1] == 1 for r in subset),
        )
    print(
        "First input precedes tool results for this turn. No inference of cost or quota."
    )


if __name__ == "__main__":
    import os
    from pathlib import Path

    root = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    report(
        sorted(root.rglob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)[
            :20
        ]
    )
