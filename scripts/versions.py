"""Build or verify the collection's independent Skill versions, offline."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import tomllib

if __package__:
    from . import skills
else:
    import skills


NUMBER = r"(?:0|[1-9][0-9]*)"
IDENT = rf"(?:{NUMBER}|[0-9A-Za-z-]*[A-Za-z-][0-9A-Za-z-]*)"
VERSION = re.compile(rf"{NUMBER}\.{NUMBER}\.{NUMBER}(?:-{IDENT}(?:\.{IDENT})*)?")


def version(value: str) -> str:
    if not isinstance(value, str) or not VERSION.fullmatch(value):
        raise ValueError(f"Expected X.Y.Z with optional prerelease suffix, got {value!r}")
    return value


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def declaration(path: Path, pattern: str) -> str:
    values = re.findall(pattern, read(path), re.M)
    if len(values) != 1:
        raise ValueError(f"Expected one version declaration in {path}")
    value = values[0]
    return version(value + ".0" if value.count(".") == 1 else value)


def component(root: Path, name: str) -> dict:
    src = root / "skills" / name
    docs = root / "docs/components" / name
    log = src / "CHANGELOG.md"
    if not log.exists():
        log = docs / "CHANGELOG.md"
    headings = [h for h in re.findall(r"^## (.+)$", read(log), re.M)
                if not h.lower().startswith("unreleased")]
    if not headings:
        raise ValueError(f"{name} needs a versioned changelog entry")
    # PI Card keeps its historical entries oldest first.
    current = headings[-1] if name == "pi-card" else headings[0]
    logged = version(current.split()[0].strip("[]").removeprefix("v"))
    source, value = log, logged
    checks = {}
    if name in {"sci-plot", "research-lookup-enhanced"}:
        source = (src if name == "sci-plot" else docs) / "pyproject.toml"
        value = tomllib.loads(read(source))["project"]["version"]
        if name == "sci-plot":
            checks["runtime"] = declaration(src / "src/sci_plot/__init__.py", r'^__version__ = "([^"]+)"$')
        else:
            for file in ("README.md", "README.zh-CN.md"):
                checks[file] = declaration(docs / file, r"^\| (?:Project version|项目版本) \| `([^`]+)`")
    elif name == "research-opportunity-mapper":
        source = src / "scripts/rom_contract.py"
        value = declaration(source, r'^SKILL_VERSION = "([^"]+)"$')
    elif name in {"sciverse-research", "zotero-literature-note"}:
        source = docs / "VERSION"
        value = read(source).strip()
        if name == "sciverse-research":
            checks["contract"] = json.loads(read(docs / "sciverse-skill.json"))["version"]
    elif name == "pi-card":
        source = src / "distribution.json"
        value = json.loads(read(source))["version"]
        checks["title"] = declaration(src / "SKILL.md", r"^# .*\(`pi-card` v([\d.]+)\)$")
    elif name == "insight":
        source = src / "SKILL.md"
        value = declaration(source, r"^# .* · V([\d.]+)$")
        checks["title"] = declaration(src / "README.md", r"^# .*V([\d.]+)$")
    checks["changelog"] = logged
    for label, other in checks.items():
        if other != version(value):
            raise ValueError(f"{name}: {label} says {other}, {source.name} says {value}")
    return {"version": value, "source": source.relative_to(root).as_posix(),
            "changelog": log.relative_to(root).as_posix(),
            "tree_sha256": skills.validate_skill(name, root)["tree_sha256"]}


def build(root: Path) -> dict:
    match = re.search(r"^## v(\S+) - ", read(root / "CHANGELOG.md"), re.M)
    if not match:
        raise ValueError("Missing collection version in CHANGELOG.md")
    release = version(match[1])
    notes = root / f"docs/releases/v{release}.md"
    if read(notes).splitlines()[0] != f"# Research Collab v{release}":
        raise ValueError(f"Check release title in {notes}")
    for file in ("README.md", "README.zh-CN.md"):
        if f"[v{release}](https://github.com/Fona1347/research-collab/releases/tag/v{release})" not in read(root / file):
            raise ValueError(f"Check current release link in {file}")
    return {"format": 1, "collection": "research-collab", "version": release,
            "skills": {name: component(root, name) for name in skills.select(None, root)}}


def compatibility(text: str, records: dict) -> str:
    seen = set()
    def replace(row):
        name = row[1]
        if name not in records or name in seen:
            raise ValueError(f"Unexpected or duplicate compatibility row: {name}")
        seen.add(name)
        record = records[name]
        return f"| {name} | [{record['version']}](../{record['changelog']}) |"
    text = re.sub(r"^\| ([a-z][a-z0-9-]*) \| [^|\n]* \|", replace, text, flags=re.M)
    if seen != records.keys():
        raise ValueError(f"Missing compatibility rows: {records.keys() - seen}")
    return text


def check(root: Path, write=False) -> dict:
    result = build(root)
    doc = root / "docs/compatibility.md"
    outputs = {root / "versions.json": skills.json_bytes(result),
               doc: compatibility(read(doc), result["skills"]).encode("utf-8")}
    for path, data in outputs.items():
        if not path.exists() or path.read_bytes() != data:
            if not write:
                raise ValueError(f"Stale {path.name}. Run python scripts/versions.py --write and review the diff")
            skills.atomic_write(path, data)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Refresh the manifest and compatibility table")
    args = parser.parse_args()
    try:
        data = check(skills.ROOT, args.write)
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"Version check failed: {error}")
    print(f"Research Collab {data['version']} / {len(data['skills'])} Skills")
