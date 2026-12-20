"""Astra local read-only context tools. stdout belongs to MCP."""

import ast
import hashlib
import os
import re
from collections import Counter, OrderedDict
from pathlib import Path
from threading import Lock

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

app = FastMCP("astra", log_level="WARNING")
ROOT = Path.cwd().resolve()
SKIP = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".next",
    "dist",
    "build",
    "target",
    ".cache",
    ".godot",
    "vendor",
}
PRIVATE = {
    ".ssh",
    ".aws",
    ".codex",
    ".gnupg",
    ".npmrc",
    ".netrc",
    "credentials.json",
    "auth.json",
    "id_rsa",
    "id_ed25519",
    "secrets.json",
    ".pypirc",
    ".kube",
}
MAX = 8 << 20
SIG = re.compile(
    r"^\s*(?:(?:export|public|private|protected|static|abstract|default|async|pub|final|sealed|override)\s+)*(?:class|def|function|interface|type|struct|enum|fn|func|trait|impl|namespace|record|module|const|let|var)\s+|^#{1,6} "
)
ERROR = re.compile(
    r"\b(?:err(?:or)?s?|fail(?:ed|ure|ures)?|fatal|panic|exception|warning|traceback|ошиб\w*|сбой)\b|\w+(?:Error|Exception):",
    re.IGNORECASE,
)


def tool(fn):
    return app.tool(
        structured_output=False,
        annotations=ToolAnnotations(
            readOnlyHint=True, openWorldHint=False, destructiveHint=False
        ),
    )(fn)


def allowed(name):
    s = name.casefold().rstrip(" .")
    return not (
        s in PRIVATE
        or s.startswith(".env")
        or ":" in name
        or s.endswith((".pem", ".key", ".pfx", ".p12", ".kdbx"))
    )


def local(path):
    if ROOT.parent == ROOT or ROOT == Path.home():
        raise ValueError("Open a specific project folder first.")
    p = Path(path)
    if p.anchor or ".." in p.parts:
        raise ValueError("Use a relative path inside the project.")
    target = ROOT
    for part in p.parts:
        if not allowed(part):
            raise ValueError("Private or unsupported path")
        target /= part
        if target.is_symlink() or target.is_junction():
            raise ValueError("Links are excluded")
    target = target.resolve(strict=True)
    if not target.is_relative_to(ROOT):
        raise ValueError("Outside project")
    return target


def read(p, limit=MAX):
    if not p.is_file() or p.stat().st_size > limit:
        raise ValueError(f"Expected regular file <= {limit} bytes")
    with p.open("rb") as stream:
        b = stream.read(limit + 1)
    if len(b) > limit or b"\0" in b:
        raise ValueError("Binary or oversized input")
    return b.decode("utf-8-sig")


def page(body, offset, budget, known=""):
    if not 256 <= budget <= 12000 or not 0 <= offset <= len(body):
        raise ValueError("budget 256..12000, offset within result")
    tag = hashlib.sha256(body.encode()).hexdigest()[:16]
    if known == tag and offset == 0:
        return "unchanged " + tag
    if offset and known and known != tag:
        raise ValueError("Result changed; restart at offset 0")
    end = offset + budget - 100
    return (
        f"id={tag} chars={len(body)} next={end if end < len(body) else '-'}\n"
        + body[offset:end]
    )


@tool
def excerpt(
    path: str,
    start: int = 1,
    count: int = 60,
    offset: int = 0,
    budget: int = 3200,
    known: str = "",
) -> str:
    """Exact numbered UTF-8 lines. Pass same request's id as known to skip repeats or guard paging."""
    if start < 1 or not 1 <= count <= 2000:
        raise ValueError("start >= 1, count 1..2000")
    lines = read(local(path)).splitlines()
    body = f"{len(lines)} lines\n" + "\n".join(
        f"{n} {s}" for n, s in enumerate(lines[start - 1 : start - 1 + count], start)
    )
    return page(body, offset, budget, known)


_history = OrderedDict()
_lock = Lock()


@tool
def bundle(
    ranges: list[tuple[str, int, int]],
    base: str = "",
    offset: int = 0,
    budget: int = 4000,
    known: str = "",
) -> str:
    """Batch [path,first,last] inclusive. After reading all pages pass snapshot as base for exact changed lines. Keep base fixed during paging."""
    if (
        not 1 <= len(ranges) <= 24
        or any(a < 1 or b < a for _, a, b in ranges)
        or sum(b - a + 1 for _, a, b in ranges) > 2000
    ):
        raise ValueError("Use 1..24 ranges, up to 2000 lines total")
    by_file = {}
    for path, a, b in ranges:
        by_file.setdefault(path, set()).update(range(a, b + 1))
    key = tuple(ranges)
    with _lock:
        previous = _history.get((key, base)) if base else None
    hashes = {}
    rows = []
    remaining = 16 << 20
    for name, numbers in by_file.items():
        path = local(name)
        src = read(path, min(remaining, MAX))
        remaining -= len(src.encode())
        lines = src.splitlines()
        changed = []
        for n in sorted(numbers):
            pos = (name, n)
            if n > len(lines):
                if previous and pos in previous:
                    changed.append(f"{n} <past EOF>")
                continue
            text = lines[n - 1]
            hashes[pos] = hashlib.blake2s(text.encode(), digest_size=16).digest()
            if previous is None or previous.get(pos) != hashes[pos]:
                changed.append(f"{n} {text}")
        hashes[name, 0] = len(lines)
        if changed or previous is None or previous.get((name, 0)) != len(lines):
            rows.append(f"@ {name} lines={len(lines)}")
            rows.extend(changed)
    tag = hashlib.sha256(repr((key, hashes)).encode()).hexdigest()[:16]
    with _lock:
        _history[key, tag] = hashes
        _history.move_to_end((key, tag))
        while len(_history) > 24:
            _history.popitem(last=False)
    mode = "delta" if previous is not None else "full"
    body = f"snapshot={tag} {mode}\n" + "\n".join(rows)
    return page(body, offset, budget, known)


@tool
def outline(path: str, offset: int = 0, budget: int = 2400, known: str = "") -> str:
    """Python definition ranges or heuristic declaration lines for other source/Markdown."""
    p = local(path)
    src = read(p)
    if p.suffix == ".py" and len(src) < 1000000:
        try:
            tree = ast.parse(src)
            nodes = sorted(
                (
                    n
                    for n in ast.walk(tree)
                    if isinstance(
                        n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
                    )
                ),
                key=lambda n: n.lineno,
            )
            return page(
                "\n".join(f"{n.lineno}-{n.end_lineno} {n.name}" for n in nodes),
                offset,
                budget,
                known,
            )
        except (SyntaxError, RecursionError):
            mode = "parse failed; heuristic"
    else:
        mode = "heuristic"
    return page(
        mode
        + "\n"
        + "\n".join(
            f"{i} {s.strip()[:160]}"
            for i, s in enumerate(src.splitlines(), 1)
            if SIG.match(s[:300])
        ),
        offset,
        budget,
        known,
    )


@tool
def diagnose(path: str, offset: int = 0, budget: int = 2400, known: str = "") -> str:
    """Group exact duplicate diagnostic lines in a UTF-8 log. Return counts, first lines and tail."""
    lines = read(local(path)).splitlines()
    counts = Counter()
    first = {}
    for n, line in enumerate(lines, 1):
        if ERROR.search(line):
            counts[line] += 1
            first.setdefault(line, n)
    body = [
        f"{len(lines)} lines; {sum(counts.values())} matches; {len(counts)} distinct; last 3:"
    ]
    body.extend(s[:240] for s in lines[-3:])
    body.extend(f"{first[s]} x{c} {s[:320]}" for s, c in counts.items())
    return page("\n".join(body), offset, budget, known)


@tool
def survey(
    folder: str = ".",
    query: str = "",
    suffix: str = "",
    offset: int = 0,
    budget: int = 2800,
    known: str = "",
) -> str:
    """Project file sizes or literal case-sensitive matches. Skips generated dirs, links, hidden files. Narrow by folder/suffix."""
    base = local(folder)
    if not base.is_dir() or len(query) > 512:
        raise ValueError("Directory and query <=512 chars required")
    rows = []
    skipped = seen = size = entries = 0
    state = "filtered"

    def fail(err):
        raise err

    for root, dirs, files in os.walk(base, onerror=fail):
        directory = Path(root)
        dirs[:] = sorted(
            d
            for d in dirs
            if d.casefold() not in SKIP
            and allowed(d)
            and not d.startswith(".")
            and not (directory / d).is_symlink()
            and not (directory / d).is_junction()
        )
        entries += 1 + len(files)
        if entries > 15000:
            state = "partial: entry limit, narrow folder"
            break
        for f in sorted(files):
            if f.startswith(".") or not allowed(f) or not f.endswith(suffix):
                continue
            rel = (directory / f).relative_to(ROOT).as_posix()
            try:
                p = local(rel)
                length = p.stat().st_size
                seen += 1
                if not query:
                    rows.append(f"{rel} {length}")
                    continue
                if length > 1 << 20:
                    skipped += 1
                    continue
                size += length
                if size > 32 << 20 or seen > 2500:
                    state = "partial: scan limit, narrow folder"
                    break
                for n, s in enumerate(read(p, 1 << 20).splitlines(), 1):
                    pos = s.find(query)
                    if pos >= 0:
                        rows.append(f"{rel}:{n} {s[max(0, pos - 48) : pos + 100]}")
                        if len(rows) >= 3000:
                            state = "partial: match limit, narrow query"
                            break
            except (OSError, ValueError):
                skipped += 1
            if state.startswith("partial"):
                break
        if state.startswith("partial"):
            break
    header = f"{state}; candidates={seen} unread={skipped} rows={len(rows)}\n"
    return page(header + "\n".join(rows), offset, budget, known)


if __name__ == "__main__":
    app.run(transport="stdio")
