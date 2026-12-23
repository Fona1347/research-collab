#!/usr/bin/env python3
"""Make a portable evidence handoff for one or more *already read* papers.

Does not fetch, open a library, run a parser or decide whether a finding is true.
All local filenames are resolved under the explicit topic root. No paths or excerpts
of source files are required in the exported records.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit


def require(test, reason):
    if not test:
        raise ValueError(reason)


def digest(x):
    raw = json.dumps(x, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def read(path):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "duplicate key")
        return obj
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def inside(root, name):
    require(isinstance(name, str) and name.strip() and not Path(name).anchor and
            not any(x in name for x in (":", "\x00")) and ".." not in Path(name).parts, "need a relative file")
    p = root / name
    require(p.resolve() == p and p.is_relative_to(root), "redirected or outside file")
    return p


def text(x, name):
    require(isinstance(x, str) and len(x.strip()) >= 3 and x.strip().lower() not in
            {"tbd", "n/a", "none", "unknown", "todo", "not checked"}, "missing "+name)
    return x.strip()


def bounded(row, required, optional=""):
    require(isinstance(row, dict), "expected an object")
    missing = set(required.split()) - row.keys()
    extra = row.keys() - set((required+" "+optional).split())
    require(not missing and not extra, "missing " + str(sorted(missing)) + ", extra " + str(sorted(extra)))


def spans(values, lines):
    require(isinstance(values, list) and values, "supply the portions actually inspected")
    last = 0
    for pair in values:
        require(isinstance(pair, list) and len(pair) == 2 and all(type(n) is int for n in pair)
                and last < pair[0] <= pair[1] <= lines, "invalid, unsorted or overlapping line ranges")
        last = pair[1]
    return values


def material(root, row):
    """Resolve a portable body or a catalog index. The consumer must recheck live sources."""
    if row.get("catalog"):
        require(not row.get("body"), "choose one origin")
        label = row["catalog"]
        require(re.fullmatch("[a-zA-Z0-9_-]{1,50}", label), "invalid catalog label")
        doc = read(inside(root, "raw/literature/"+label+"/catalog.json"))
        data = doc["data"]
        require(digest(data) == doc["sha256"] and data["schema"] == "literature-materials/1"
                and data["batch"] == label and data.get("final", True) is True, "invalid catalog")
        item = data["items"][row["id"]]
        req, art = item["request"], item["artifact"]
        require(item["state"] == "obtained" and req["id"] == row["id"]
                and (req.get("doi") or "").lower() == (row.get("doi") or "").lower()
                and req["title"] == row["title"], "identity differs from catalog")
        return {"batch": label, "catalog_sha256": doc["sha256"], "service": art["service"],
                "text_sha256": art["text_sha256"], "lines": art["lines"]}
    if row.get("body"):
        content = inside(root, row["body"]).read_text(encoding="utf-8-sig")
        require(content.strip(), "empty body")
        text(row["identity_check"], "identity check")
        return {"service": "local-text", "text_sha256": hashlib.sha256(content.encode()).hexdigest(),
                "lines": len(content.splitlines())}
    return None


def reading(root, row):
    bounded(row, "id title depth scope takeaway limitation findings",
            "doi catalog body identity_check ranges methods countercheck controls judgment source_url")
    require(re.fullmatch(r"R[1-9]\d*", row["id"]), "use a stable paper ID")
    out = {k: text(row[k], k) for k in ("title", "takeaway", "limitation")}
    out["id"] = row["id"]
    if "doi" in row:
        require(re.fullmatch(r"10\.\d{4,9}/[^\s<>]+", row["doi"]), "malformed DOI")
        out["doi"] = row["doi"].lower()
    if "source_url" in row:
        u = urlsplit(row["source_url"])
        require(u.scheme in {"https", "http"} and u.hostname and not (u.username or u.password)
                and not re.search(r"(token|signature|password|key|cookie|auth)=", u.query, re.I),
                "stable public URL only")
        out["source_url"] = row["source_url"]
    depth, scope = row["depth"], row["scope"]
    require(depth in {"skim", "deep", "audit"}, "invalid reading depth")
    require(scope in {"abstract", "excerpt", "sections", "complete"}, "invalid reading scope")
    out.update(depth=depth, scope=scope)
    src = material(root, row)
    if "identity_check" in row:
        out["identity_check"] = text(row["identity_check"], "identity check")
    if src:
        out["material"] = src
    if scope in {"sections", "complete"}:
        require(src and src["lines"] > 0, "verify the body before reading")
        out["ranges"] = spans(row.get("ranges"), src["lines"])
        if scope == "complete":
            require(depth != "skim" and out["ranges"] == [[1, src["lines"]]],
                    "complete means every line of this version was read")
    else:
        require(depth == "skim" and "ranges" not in row, "do not promote a snippet to a close reading")
    if depth != "skim":
        out["methods"] = text(row.get("methods"), "methods and boundary")
        out["countercheck"] = text(row.get("countercheck"), "countercheck")
    else:
        require(not {"methods", "countercheck"} & row.keys(), "reserve method checks for deep or audit")
    if depth == "audit":
        controls = row.get("controls")
        bounded(controls, "identity measurement comparator confound external reproducibility")
        out["controls"] = {k: text(v, "audit "+k) for k, v in controls.items()}
        require(row.get("judgment") in {"supported", "qualified", "unresolved", "contradicted"},
                "audit needs a scoped judgment")
        out["judgment"] = row["judgment"]
    else:
        require(not {"controls", "judgment"} & row.keys(), "do not attribute audit decisions to a lighter mode")
    require(isinstance(row["findings"], list) and row["findings"], "record at least one actual finding")
    entries, seen = [], set()
    for f in row["findings"]:
        bounded(f, "locator observation basis", "lines image visual_check")
        loc = text(f["locator"], "locator")
        require(loc not in seen, "repeated locator, group the related observations")
        seen.add(loc)
        basis = f["basis"]
        require(basis in {"abstract", "excerpt", "text", "figure", "table", "equation"}, "invalid evidence basis")
        if scope == "abstract":
            require(basis == "abstract", "abstract only")
        if scope == "excerpt":
            require(basis in {"abstract", "excerpt"}, "excerpt only")
        entry = {"locator": loc, "observation": text(f["observation"], "observation"), "basis": basis}
        if basis not in {"abstract", "excerpt"}:
            require(src and out.get("ranges"), "need an inspected body")
            a, b = spans([f.get("lines")], src["lines"])[0]
            require(any(lo <= a and b <= hi for lo, hi in out["ranges"]), "outside the portions read")
            entry["lines"] = [a, b]
        else:
            require("lines" not in f, "do not register body lines for an abstract or excerpt")
        if "image" in f:
            require(basis in {"figure", "table", "equation"}, "unexpected visual claim")
            p = inside(root, f["image"])
            content = p.read_bytes()
            require(content.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")), "supply the inspected PNG or JPEG")
            entry["image_sha256"] = hashlib.sha256(content).hexdigest()
            entry["visual_check"] = text(f.get("visual_check"), "what was visible, including axes and units")
        else:
            require(basis != "figure" and "visual_check" not in f, "a caption is not a checked figure")
        entries.append(entry)
    if scope in {"sections", "complete"}:
        require(any("lines" in f for f in entries), "no body evidence")
    out["findings"] = entries
    return out


def packet(root, rows):
    require(isinstance(rows, list) and rows, "expected a nonempty array")
    entries = [reading(root, row) for row in rows]
    require(len(entries) == len({x["id"] for x in entries}), "duplicate paper ID")
    dois = [x["doi"] for x in entries if x.get("doi")]
    require(len(dois) == len(set(dois)), "deduplicate papers")
    data = {"schema": "paper-reading/1", "readings": entries}
    return {"data": data, "sha256": digest(data)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, help="Topic root owning the reading material")
    cli.add_argument("records", type=Path, help="UTF-8 JSON list of actual readings")
    cli.add_argument("--output", help="New topic-relative handoff. Omit for verification only.")
    args = cli.parse_args()
    try:
        root = args.root.resolve(strict=True)
        result = packet(root, read(args.records))
        if args.output:
            p = inside(root, args.output)
            require(p.suffix == ".json", "choose a new JSON handoff")
            with p.open("x", encoding="utf-8", newline="\n") as file:
                json.dump(result, file, indent=2, ensure_ascii=False, allow_nan=False)
                file.write("\n")
        print(json.dumps({"count": len(result["data"]["readings"]), "sha256": result["sha256"]}))
        return 0
    except (ValueError, KeyError, OSError, TypeError, AttributeError) as e:
        print("Reading handoff: "+str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
