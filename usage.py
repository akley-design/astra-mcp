"""Read aggregate counters only. Never print transcript text or session identifiers."""

import json
import os
from collections import Counter
from pathlib import Path


def latest(path):
    total = None
    models = set()
    broken = 0
    with path.open("rb") as stream:
        for line in stream:
            if b'"token_count"' not in line and b'"turn_context"' not in line:
                continue
            try:
                obj = json.loads(line)
            except (UnicodeError, json.JSONDecodeError):
                broken += 1
                continue
            v = obj.get("payload") or {}
            if obj.get("type") == "turn_context" and v.get("model"):
                models.add(v["model"])
            if obj.get("type") == "event_msg" and v.get("type") == "token_count":
                usage = (v.get("info") or {}).get("total_token_usage")
                if usage:
                    total = usage
    return (next(iter(models)) if len(models) == 1 else "mixed/unknown"), total, broken


def main():
    root = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    files = sorted(
        root.rglob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True
    )[:20]
    counts = Counter()
    skipped = broken = 0
    print("Latest local session files | input | cached subset | output | model")
    for path in files:
        try:
            model, total, errors = latest(path)
        except OSError:
            skipped += 1
            continue
        broken += errors
        if not total:
            skipped += 1
            continue
        keys = ("input_tokens", "cached_input_tokens", "output_tokens")
        row = {k: total.get(k, 0) for k in keys}
        counts.update(row)
        print(" ".join(f"{v:12,}" for v in row.values()), model)
    print(
        "Uncached input:",
        counts["input_tokens"] - counts["cached_input_tokens"],
        "Output:",
        counts["output_tokens"],
        "Skipped files:",
        skipped,
        "Malformed rows:",
        broken,
    )
    print("Session snapshots may overlap. Not billing or remaining quota.")


if __name__ == "__main__":
    main()
