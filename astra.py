import argparse
import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
CLI = shutil.which("codex.exe")
if not CLI:
    location = subprocess.check_output(
        [
            "powershell.exe",
            "-NoProfile",
            "-Command",
            "(Get-AppxPackage OpenAI.Codex).InstallLocation",
        ],
        text=True,
    ).strip()
    if location:
        CLI = str(Path(location) / "app/resources/codex.exe")
CAPCUT = "CapCut@CapCut"
TERRA = "gpt-6.1-terra"


INDEX = Path(__file__).resolve().with_name("copies.json")


def duplicates(refresh=False):
    base = ROOT / "skills"
    refresh = refresh or not INDEX.exists()
    known = set(json.loads(INDEX.read_text())) if not refresh else None
    for folder in sorted(base.glob("*__*")):
        if known is not None and folder.name not in known:
            continue
        original = base / folder.name.split("__", 1)[1]
        if not (original / "SKILL.md").is_file() or not (folder / "SKILL.md").is_file():
            continue
        if (
            folder.is_symlink()
            or folder.is_junction()
            or original.is_symlink()
            or original.is_junction()
        ):
            continue
        files = (
            [f for f in folder.rglob("*") if f.is_file()]
            if refresh
            else [folder / "SKILL.md"]
        )
        if all(
            (original / f.relative_to(folder)).is_file()
            and (original / f.relative_to(folder)).read_bytes() == f.read_bytes()
            for f in files
        ):
            yield (folder / "SKILL.md").as_posix()


def options(full=False):
    args = []
    if full:
        return ["-c", 'model_verbosity="high"']
    args += ["-c", 'model_verbosity="low"']
    config = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8-sig"))
    if CAPCUT in config.get("plugins", {}):
        args += ["-c", "plugins.CapCut@CapCut.enabled=false"]
    if not config.get("skills", {}).get("config"):
        entries = []
        for path in duplicates():
            entries.append(
                "{path=" + json.dumps(path, ensure_ascii=False) + ",enabled=false}"
            )
        if entries:
            args += ["-c", "skills.config=[" + ",".join(entries) + "]"]
    return args


def catalog(skills):
    roots = {}
    paths = []
    for line in skills.splitlines():
        if line.startswith("- `r") and "` = `" in line:
            alias, path = line[3:-1].split("` = `", 1)
            roots[alias] = path
        elif ": (file: " in line:
            name, ref = line[2:-1].split(": (file: ", 1)
            alias, rel = ref.split("/", 1)
            paths.append((name, roots[alias] + "/" + rel))
        elif line.startswith("- ") and " [r" in line and line.endswith("]"):
            name, alias = line[2:-1].rsplit(" [", 1)
            paths.append((name, roots[alias] + "/" + name.split(":")[-1] + "/SKILL.md"))
    return sorted(paths)


def measure(args):
    data = json.loads(
        subprocess.check_output(
            [CLI, *args, "debug", "prompt-input", "hello"], timeout=60
        )
    )
    skills = next(
        c["text"]
        for item in data
        for c in item.get("content", [])
        if "<skills_instructions>" in c.get("text", "")
    )
    entries = catalog(skills)
    names = {name for name, _ in entries}
    if not names:
        raise ValueError("Unknown catalog format")
    print(
        "JSON bytes:",
        len(json.dumps(data, ensure_ascii=False).encode()),
        "catalog chars:",
        len(skills),
        "entries:",
        len(entries),
        "names:",
        len(names),
        "CapCut tools:",
        "mcp__capcut_creation_resource" in str(data),
    )
    return names


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--pick", action="store_true")
    parser.add_argument(
        "--terra", action="store_true", help="Use GPT-6.1 Terra for this session"
    )
    opt = parser.parse_args()
    if not CLI:
        raise FileNotFoundError("Codex CLI missing")
    if opt.pick:
        from tkinter.filedialog import askdirectory

        selected = askdirectory(
            initialdir=INDEX.parent.parent,
            mustexist=True,
            title=("GPT-6.1 Terra" if opt.terra else "Astra") + " — выбери проект",
        )
        if not selected:
            return
        opt.folder = Path(selected)
    os.chdir(opt.folder)
    if opt.refresh:
        copies = [Path(p).parent.name for p in duplicates(True)]
        INDEX.write_text(json.dumps(copies))
        print("Verified:", len(copies))
        return
    model = ["-m", TERRA] if opt.terra else []
    args = model + options(opt.full)
    if opt.compare:
        print("Global configuration", TERRA if opt.terra else "")
        before = measure(model)
        print("Optional launcher")
        after = measure(args)
        print("Removed:", sorted(before - after)[:15])
        return
    sys.exit(subprocess.call([CLI, *args]))


if __name__ == "__main__":
    main()
