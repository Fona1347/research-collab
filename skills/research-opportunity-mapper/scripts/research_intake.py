#!/usr/bin/env python3
"""Read-only adapters for scouting, evidence review and equipment profiles."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlsplit

from rom_contract import ContractError, SKILL_ID, workspace_relative

LANES = ("anchor", "frontier", "baseline", "neighbor", "challenge", "translation")
TYPES = {"observation": "existence", "comparison": "comparative", "mechanism": "mechanism",
         "generalization": "generalization", "system": "system-value", "novelty": "open-position"}
ACCESS = ("abstract", "page", "full")
BASE_FILES = {"capability-table.md", "reuse-interfaces.md", "capability-addendum.md",
              "reuse-interfaces-addendum.md", "README.md"}


def require(ok, message):
    if not ok:
        raise ContractError(message)


def text(value, field):
    require(isinstance(value, str) and value.strip()
            and value.strip().casefold() not in ("...", "tbd", "todo", "?", "待填")
            and not re.search(r"[\x00-\x1f]", value), f"Missing or invalid {field}")
    return value.strip()


def checked_date(day, cutoff):
    try:
        parsed = date.fromisoformat(text(day, "as_of"))
    except ValueError as exc:
        raise ContractError("Use an ISO as_of date") from exc
    require(day == parsed.isoformat() and parsed <= cutoff, "Invalid date or snapshot after cutoff")
    return parsed


def checked_url(url):
    try:
        part = urlsplit(text(url, "url"))
        ok = part.scheme in ("http", "https") and part.hostname and part.username is None
    except ValueError as exc:
        raise ContractError("Malformed URL") from exc
    require(ok and not re.search(r'[\s<>"\\]|(?:token|key|signature|cookie|auth|password)=', url, re.I),
            "Provide a stable HTTP(S) locator without credentials")
    return part


def array(value, name):
    require(isinstance(value, list), f"{name} must be an array")
    return value


def index(rows, prefix):
    records = {}
    for row in array(rows, prefix):
        require(isinstance(row, dict), f"Invalid {prefix} record")
        key = text(row.get("id"), "id")
        require(re.fullmatch(prefix + r"[1-9]\d{0,8}", key) and key == row["id"]
                and key not in records, f"Invalid or duplicate ID {key}")
        records[key] = row
    return records


def digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate JSON field {key}")
        result[key] = value
    return result


def read_object(path):
    try:
        raw = path.read_bytes() if path is not None else sys.stdin.buffer.read()
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys,
                          parse_constant=lambda k: require(False, f"Invalid number {k}"))
    except (OSError, ValueError, RecursionError) as exc:
        raise ContractError(f"Invalid intake {path or 'stdin'}: {exc}") from exc
    require(isinstance(data, dict), "Expected a JSON object")
    return data, hashlib.sha256(raw).hexdigest()


def quick(data, cutoff):
    require(data.get("schema") == "mapper-scout/1", "Expected mapper-scout/1")
    checked_date(data.get("as_of"), cutoff)
    for key in ("question", "scope", "reason", "next"):
        text(data.get(key), key)
    decision = data.get("decision")
    require(decision in ("explore", "hold", "stop"), "Use explore, hold or stop")
    for key in ("assumptions", "unknowns"):
        items = array(data.get(key), key)
        require(items, f"Declare {key} explicitly")
        for value in items:
            text(value, key)
    refs = index(data.get("sources"), "R")
    urls = set()
    for source in refs.values():
        text(source.get("title"), "source title")
        text(source.get("locator"), "source locator")
        checked_url(source.get("url"))
        require(source.get("access") in ACCESS, "Describe actual source access")
        url = source["url"].rstrip("/")
        require(url not in urls, "Duplicate Quick source")
        urls.add(url)
    routes = array(data.get("routes"), "routes")
    require(len(routes) <= 3, "Use Standard to compare more than three routes")
    require(decision != "explore" or (routes and refs), "Explore needs a route and inspected evidence")
    names = set()
    for route in routes:
        require(isinstance(route, dict), "Invalid route")
        for key in ("mechanism", "alternative", "baseline", "pilot", "kill"):
            text(route.get(key), key)
        ident = route["mechanism"].strip().casefold()
        require(ident not in names, "Repeated mechanism")
        names.add(ident)
        links = array(route.get("evidence"), "evidence")
        require(all(isinstance(r, str) and r in refs for r in links)
                and len(links) == len(set(links)), "Unknown or repeated Quick reference")
        require(links or decision != "explore", "Each exploratory route needs a source")
    return {"kind": "scout", "use": "context-only", "brief": data,
            "limits": [] if refs else ["Hypotheses only. No inspected sources."]}


def legacy_quick(data):
    require(data.get("skill") == SKILL_ID + "-quick" and data.get("schema_version") == "1.2",
            "Expected the original Quick 1.2 manifest")
    return {"kind": "legacy-quick", "use": "context-only", "run_id": text(data.get("run_id"), "run_id"),
            "topic": text(data.get("domain"), "domain"),
            "next": "Inspect the historical report with its own validator. Recheck every source."}


def survey(envelope, cutoff):
    data = envelope.get("data")
    require(isinstance(data, dict) and data.get("schema") == "survey-evidence/1",
            "Expected a survey-evidence/1 handoff")
    checksum = digest(data)
    require(envelope.get("sha256") == checksum, "Survey digest does not match")
    snapshot = checked_date(data.get("as_of"), cutoff)
    text(data.get("topic"), "topic")
    require(type(data.get("revision")) is int and data["revision"] > 0, "Invalid revision")
    limits = array(data.get("limits"), "limits")
    for reason in limits:
        text(reason, "limit")
    require(data.get("state") == ("partial" if limits else "ready"), "State and limits disagree")
    for name in ("coverage", "cumulative_coverage"):
        coverage = data.get(name)
        require(isinstance(coverage, dict) and set(coverage) == set(LANES)
                and all(v in ("hit", "miss", "partial", "failed", "unsearched") for v in coverage.values()),
                f"Invalid {name}")
    sources = index(data.get("sources"), "R")
    claims = index(data.get("claims"), "C")
    edges = index(data.get("evidence"), "E")
    require(sources and claims and edges, "Empty handoff")
    identities = set()
    for r in sources.values():
        text(r.get("title"), "source title")
        part = checked_url(r.get("url"))
        require(r.get("status") in ("published", "official", "preprint") and r.get("access") in ACCESS,
                "Uninspected, withdrawn or unknown source")
        if "year" in r:
            require(re.fullmatch(r"\d{4}", str(r["year"])) and int(r["year"]) <= snapshot.year,
                    "Publication year exceeds snapshot")
        doi = text(r["doi"], "doi").lower() if r.get("doi") else ""
        require(not doi or re.fullmatch(r"10\.\d{4,9}/[^\s<>]+", doi), "Use a bare DOI")
        if part.hostname in ("doi.org", "dx.doi.org"):
            require(doi and unquote(part.path[1:]).lower() == doi, "Resolver DOI disagrees")
        keys = {r["url"].rstrip("/")}
        if doi:
            keys.add(doi)
        require(not keys & identities, "Duplicate source")
        identities.update(keys)
    for c in claims.values():
        for k in ("text", "wording", "condition", "limitation"):
            text(c.get(k), k)
        require(text(c.get("kind"), "kind") in TYPES
                and c.get("confidence") in ("High", "Moderate", "Low", "Insufficient"),
                "Invalid claim type or confidence")
    used_claims, used_refs, queue = set(), set(), []
    for e in edges.values():
        for k in ("source", "claim", "chain", "locator", "finding"):
            text(e.get(k), k)
        require(e["source"] in sources and e["claim"] in claims, "Dangling evidence edge")
        require(type(e.get("direct")) is bool and e.get("stance") in ("support", "limit", "against"),
                "Missing or invalid evidence assessment")
        c, r = claims[e["claim"]], sources[e["source"]]
        used_claims.add(c["id"])
        used_refs.add(r["id"])
        queue.append({"origin": f"{checksum}/{c['id']}/{e['id']}/{r['id']}",
                      "proposed_type": TYPES[c["kind"]], "claim": c, "evidence": e, "source": r,
                      "verification": "unverified", "canonical_ref": None,
                      "next": "Reopen the original. Check conditions, controls, independence and opposing evidence."})
    require(used_refs == set(sources) and used_claims == set(claims), "Orphaned claims or sources")
    return {"kind": "survey", "sha256": checksum, "use": "review-only",
            **{k: data[k] for k in ("topic", "as_of", "revision", "state", "limits",
                                   "coverage", "cumulative_coverage")}, "queue": queue}


def local(path, root):
    path = path.expanduser().resolve()
    workspace_relative(path, root, label="intake")
    require(path.is_file(), f"Expected a file at {path}")
    return path


def capabilities(root, selected, cutoff):
    """Use only declared, integrity-checked summaries in the chosen version chain."""
    selected = selected.expanduser().resolve()
    workspace_relative(selected, root, label="capability version")
    require(selected.is_dir() and re.fullmatch(r"v[1-9]\d{0,2}", selected.name),
            "Choose an explicit capability version directory such as v2")
    refs, errors = [], []
    for number in range(1, int(selected.name[1:]) + 1):
        version = f"v{number}"
        directory = selected.parent / version
        path = local(directory / "profile-manifest.json", root)
        require(path.parent == directory, "Capability manifest must be in the selected version")
        data, sha = read_object(path)
        require(data.get("profile_id") == "group-device-capabilities" and data.get("version") == version
                and data.get("profile_manifest_version") == 1, "Wrong capability profile or version")
        checked_date(data.get("created_on"), cutoff)
        require(data.get("classification") == "optional_non_evidentiary_capability_profile"
                and data.get("status") in ("ready_for_read_only_reference",
                                           "ready_for_read_only_reference_with_declared_gaps"),
                "Expected a read-only capability reference")
        refs.append(("capability-manifest", path, sha))
        seen = set()
        for item in array(data.get("files"), "profile files"):
            require(isinstance(item, dict), "Invalid profile file")
            name = text(item.get("path"), "profile path")
            require("/" not in name.replace("\\", "/").strip("/") or name.startswith("sources/"),
                    "Only declared top-level profile summaries can be read")
            require(not re.search(r"(^|[\\/])\.\.([\\/]|$)|^[/\\]|[:\\]", name), "Unsafe profile path")
            if name not in BASE_FILES:
                continue
            require(name not in seen, "Duplicate capability summary")
            seen.add(name)
            target = local(directory / name, root)
            require(target == directory / name, "Summary outside version")
            actual = hashlib.sha256(target.read_bytes()).hexdigest()
            if actual != item.get("sha256"):
                errors.append(f"{version}/{name}")
            else:
                refs.append(("capability-summary", target, actual))
        require(seen & {"capability-table.md", "capability-addendum.md"}, "Missing capability table")
    require(not errors, "Capability digest mismatch. Review, or choose an earlier explicit version: "
            + ", ".join(errors))
    return refs


def inspect_input(kind, path, cutoff):
    data, sha = read_object(path)
    try:
        if kind == "survey":
            output = survey(data, cutoff)
        elif kind == "quick":
            output = quick(data, cutoff)
        else:
            require(kind == "legacy-quick", "Unknown intake type")
            output = legacy_quick(data)
    except (TypeError, UnicodeError, RecursionError, KeyError) as exc:
        raise ContractError(f"Malformed {kind} input: {exc}") from exc
    return {**output, "input_sha256": sha}


def prepare_inputs(args, root, cutoff):
    """Record validated files as hashed, read-only CTX rows, never as parent IDs."""
    refs = []
    if args.capability_root:
        refs.extend(capabilities(root, args.capability_root, cutoff))
    for kind, role, file in (("quick", "quick-brief", args.quick_brief),
                              ("legacy-quick", "legacy-quick", args.legacy_quick),
                              ("survey", "survey-evidence", args.survey_evidence)):
        if file:
            path = local(file, root)
            review = inspect_input(kind, path, cutoff)
            refs.append((role, path, review["input_sha256"]))
    return refs


def validate_snapshot(refs, context, root):
    actual = {(row["role"], row["workspace_relpath"]): row["snapshot_sha256"] for row in context}
    for role, path, expected in refs:
        require(actual.get((role, path.relative_to(root).as_posix())) == expected,
                "Intake changed during initialization. Inspect it again.")


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kind", choices=("quick", "survey", "legacy-quick", "capabilities"))
    cli.add_argument("input", help="A JSON file, '-' for a Quick brief on stdin, or a version directory")
    cli.add_argument("--workspace-root", type=Path, default=Path.cwd())
    cli.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    args = cli.parse_args(argv)
    root = args.workspace_root.expanduser().resolve()
    try:
        if args.kind == "capabilities":
            refs = capabilities(root, Path(args.input), args.as_of)
            result = {"use": "fit-only", "files": [
                {"role": k, "path": p.relative_to(root).as_posix(), "sha256": s} for k, p, s in refs]}
        else:
            path = None if args.input == "-" and args.kind == "quick" else local(Path(args.input), root)
            result = inspect_input(args.kind, path, args.as_of)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Intake error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
