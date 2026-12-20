"""Install or undo a single Astra registration. Never copy user config into the repo."""

import datetime
import json
import os
import shutil
import sys
import tomllib
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import astra


def replace(path, old, new):
    if path.read_bytes() != old:
        raise RuntimeError(f"Concurrent change: {path}")
    tmp = path.with_name(path.name + ".astra-stage")
    with tmp.open("xb") as out:
        out.write(new)
    os.replace(tmp, path)


COMPACT = "compress_skill_paths = true # Astra compact\n"


def compact(src, undo=False):
    if undo:
        return src.replace(COMPACT, "", 1)
    if "compress_skill_paths" in tomllib.loads(src.lstrip("\ufeff")).get(
        "features", {}
    ):
        return src
    return src.replace("[features]\n", "[features]\n" + COMPACT, 1).replace(
        "[features]\r\n", "[features]\r\n" + COMPACT, 1
    )


def apply(home, undo=False):
    cfg = home / "config.toml"
    guide = home / "AGENTS.md"
    original = cfg.read_bytes()
    instructions = guide.read_bytes()
    src = original.decode("utf-8")
    doc = tomllib.loads(src.lstrip("\ufeff"))
    skills = [
        (p, home / "skills" / p.parent.name / p.name)
        for p in sorted((BASE / "skills").glob("astra-*/SKILL.md"))
    ]
    marker = "\n# BEGIN Astra MCP managed\n"
    end = "\n# END Astra MCP managed\n"
    rule = (
        marker
        + "For large code/logs use astra MCP (survey, outline, excerpt, diagnose) when it reduces output. Paths relative to project. Check partial results against source. Prefer focused reads, concise replies and no redundant reads. Preserve depth, requested detail and verification. Use native tools if unavailable."
        + end
    )
    if undo:
        left, begin, tail = src.partition(marker)
        block, finish, right = tail.partition(end)
        if not begin or not finish or rule.encode() not in instructions:
            raise RuntimeError("Missing or edited installation")
        if any(not t.exists() or t.read_bytes() != p.read_bytes() for p, t in skills):
            raise RuntimeError("Installed skill changed; inspect manually")
        new = (left + right).replace(
            'model_verbosity = "low" # Astra was high', 'model_verbosity = "high"', 1
        )
        notes = instructions.replace(rule.encode(), b"", 1)
    else:
        if (
            "astra" in doc.get("mcp_servers", {})
            or marker in src
            or marker.encode() in instructions
            or any(t.parent.exists() for _, t in skills)
            or "config" in doc.get("skills", {})
        ):
            raise RuntimeError("Existing registration or skills.config; inspect first")
        entries = list(astra.duplicates(True))
        if len(skills) != 3:
            raise RuntimeError("Missing Astra skill sources")
        block = "[mcp_servers.astra]\ncommand = " + json.dumps(
            Path(sys.executable).as_posix()
        )
        block += (
            '\nargs = ["-I", '
            + json.dumps((BASE / "server.py").as_posix())
            + "]\nstartup_timeout_sec = 20\ntool_timeout_sec = 30\n"
        )
        for p in entries:
            block += (
                "\n[[skills.config]]\npath = "
                + json.dumps(p, ensure_ascii=False)
                + "\nenabled = false\n"
            )
        new = (
            src.replace(
                'model_verbosity = "high"',
                'model_verbosity = "low" # Astra was high',
                1,
            )
            + marker
            + block
            + end
        )
        notes = instructions + rule.encode()
        print("Verified duplicate paths:", len(entries))
    new = compact(new, undo)
    parsed = tomllib.loads(compact(new, True).lstrip("\ufeff"))
    doc = tomllib.loads(compact(src, True).lstrip("\ufeff"))
    tomllib.loads(new.lstrip("\ufeff"))
    for key in ("model", "model_reasoning_effort", "plugins", "features"):
        if parsed.get(key) != doc.get(key):
            raise RuntimeError("Unexpected config change: " + key)
    backup = (
        home / "astra-backups" / datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    )
    backup.mkdir(parents=True)
    for f in (cfg, guide):
        shutil.copy2(f, backup / f.name)
    print("Backup:", backup)
    moved = []
    try:
        for p, t in skills:
            if undo:
                t.parent.rename(backup / t.parent.name)
            else:
                t.parent.mkdir(parents=True)
                shutil.copy2(p, t)
            moved.append(t)
        replace(guide, instructions, notes)
        try:
            replace(cfg, original, new.encode())
        except Exception:
            replace(guide, notes, instructions)
            raise
    except Exception:
        for t in moved:
            if undo:
                (backup / t.parent.name).rename(t.parent)
            else:
                t.parent.rename(backup / t.parent.name)
        raise
    print("Unregistered" if undo else "Registered")


if __name__ == "__main__":
    if sys.argv[1:] not in (["install"], ["undo"]):
        raise SystemExit("Use install or undo")
    apply(astra.ROOT, sys.argv[1] == "undo")
