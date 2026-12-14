#!/usr/bin/env python3
"""Zero-dependency OpenAlex + Crossref harvester and DOI verifier for `pi-card`.

Subcommands:
  discover  Disambiguate PI OpenAlex Author ID(s) from seed DOIs/ORCIDs, pull
            year-bounded works, filter homonyms by institution/domain, and save
            a clean JSON corpus summary for curation.
  verify    Batch-verify curated DOI candidates against Crossref + OpenAlex,
            strip HTML markup/entities, verify PI authorship & affiliation, and
            write `works.csv` + `sources/openalex_crossref_receipt.json`.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any, Iterable, Sequence

DEFAULT_MAILTO = "pi-card-audit@example.org"
VALID_TYPES = frozenset({
    "article",
    "review",
    "letter",
    "editorial",
    "proceedings-article",
    "conference-paper",
    "preprint",
})
PREPRINT_DOI_PREFIXES = (
    "10.48550/",         # arXiv
    "10.5281/zenodo",    # Zenodo
    "10.2139/ssrn",      # SSRN
    "10.21203/rs.",      # Research Square
    "10.26434/chemrxiv", # ChemRxiv
    "10.1101/",          # bioRxiv / medRxiv
)
REPO_MIRROR_DOI_PREFIXES = (
    "10.17863/cam.",     # Cambridge Apollo
    "10.34734/fzj-",     # FZJ JuSER
    "10.18154/rwth-",    # RWTH Publications
    "10.14279/",         # TU Berlin DepositOnce
)
PREPRINT_VENUE_SUBSTRINGS = (
    "arxiv",
    "ssrn",
    "zenodo",
    "research square",
    "preprint",
)
CSV_FIELDNAMES = (
    "year",
    "venue",
    "title",
    "doi",
    "pi_role",
    "work_type",
    "topic_tag",
    "playbook_tag",
    "relevance_to_me",
    "verification_source",
)

_ELEMENT_SYMBOLS = (
    "He|Li|Be|Ne|Na|Mg|Al|Si|Cl|Ar|Ca|Sc|Ti|Cr|Mn|Fe|Co|Ni|Cu|Zn|Ga|Ge|As|Se|Br|Kr|"
    "Rb|Sr|Zr|Nb|Mo|Tc|Ru|Rh|Pd|Ag|Cd|In|Sn|Sb|Te|Xe|Cs|Ba|La|Ce|Pr|Nd|Pm|Sm|Eu|Gd|"
    "Tb|Dy|Ho|Er|Tm|Yb|Lu|Hf|Ta|Re|Os|Ir|Pt|Au|Hg|Tl|Pb|Bi|Po|At|Rn|Fr|Ra|Ac|Th|Pa|"
    "Np|Pu|Am|Cm|Bk|Cf|H|B|C|N|O|F|P|S|K|V|Y|I|W|U"
)
_ANION_SYMBOLS = "O|S|Se|Te|N|P|As|Sb|F|Cl|Br|I|C|B"
_NON_WORD_ELEMENTS = (
    "Li|Na|Mg|Al|Si|Ca|Sc|Ti|Cr|Mn|Fe|Co|Ni|Cu|Zn|Ga|Ge|Se|Rb|Sr|Zr|Nb|Mo|Ru|Rh|Pd|"
    "Ag|Cd|Sn|Sb|Te|Cs|Ba|La|Ce|Pr|Nd|Sm|Eu|Gd|Tb|Dy|Ho|Er|Tm|Yb|Lu|Hf|Ta|Re|Os|Ir|"
    "Pt|Au|Hg|Tl|Pb|Bi"
)
_NON_FORMULA_STEMS = frozenset({
    "IN", "IS", "ON", "OF", "NO", "SO", "US", "UP", "AS", "AT", "AN", "OR", "IF",
    "TO", "BY", "PC", "IC", "OC", "SC", "FC", "VC", "DC", "AC", "NC", "RC", "RF",
    "AI", "UI", "OS", "PS", "VS", "UN", "CN", "CS", "FS", "HS", "KS", "NS", "SS",
})
_UNIT_AFTER_HYPHEN = r"(?:nm|um|mm|cm|m|V|mV|kV|A|mA|uA|W|mW|GHz|MHz|kHz|Hz|bit|bits|D|T)\b"
_MULTI_ELEM_STOICH_RE = re.compile(
    rf"\b((?:(?:{_ELEMENT_SYMBOLS})\d*(?:\.\d+)?)+(?:{_ANION_SYMBOLS}))\s+([2-9]|0\.\d+)(?![\dA-Za-z°%])(?!-{_UNIT_AFTER_HYPHEN})"
)
_BINARY_SPACED_RE = re.compile(
    rf"\b({_ELEMENT_SYMBOLS})\s+([2-9])\s+({_ANION_SYMBOLS})\s+([2-9])(?![\dA-Za-z°%])(?!-{_UNIT_AFTER_HYPHEN})"
)
_DECIMAL_ALLOY_RE = re.compile(
    rf"\b({_NON_WORD_ELEMENTS})\s+(0\.\d+)(?=\s+(?:{_ELEMENT_SYMBOLS})(?:\d|\b))"
)
_ADJ_FORMULA_CHUNK_RE = re.compile(
    rf"\b((?:(?:{_ELEMENT_SYMBOLS})\d+(?:\.\d+)?)+)\s+((?:{_ELEMENT_SYMBOLS})\d+(?:\.\d+)?)(?![\dA-Za-z°%])(?!-{_UNIT_AFTER_HYPHEN})"
)
_TRAIL_ALLOY_ANION_RE = re.compile(
    rf"\b((?:(?:{_ELEMENT_SYMBOLS})0\.\d+){{2,}})\s+({_ANION_SYMBOLS})(?![a-z])"
)


def _join_multi_elem_stoich(match: re.Match[str]) -> str:
    stem, num = match.group(1), match.group(2)
    if stem in _NON_FORMULA_STEMS:
        return match.group(0)
    return f"{stem}{num}"


def clean_text(raw: str) -> str:
    """Strip Crossref/OpenAlex HTML tags, entities, and typographic hyphen noise."""
    if not raw:
        return ""
    text = html.unescape(raw)
    # Remove spaces immediately preceding/inside <sub>/<sup> so "MoS <sub>2</sub>" -> "MoS2"
    text = re.sub(r"\s*<(?:sub|sup)[^>]*>\s*", "", text, flags=re.I)
    text = re.sub(r"\s*</(?:sub|sup)>", "", text, flags=re.I)
    text = re.sub(r"<(?:i|b|em|scp|italic|bold)[^>]*>", "", text, flags=re.I)
    text = re.sub(r"</(?:i|b|em|scp|italic|bold)>", "", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("\u2010", "-").replace("\u2011", "-").replace("\u2013", "-").replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    # Join ONLY genuine bare chemical formula fragments (never prose like "of 4.8-V", "An 8-bit", "A 619")
    text = _DECIMAL_ALLOY_RE.sub(r"\1\2", text)
    text = _BINARY_SPACED_RE.sub(r"\1\2\3\4", text)
    for _ in range(3):
        text = _ADJ_FORMULA_CHUNK_RE.sub(r"\1\2", text)
        text = _TRAIL_ALLOY_ANION_RE.sub(r"\1\2", text)
        text = _MULTI_ELEM_STOICH_RE.sub(_join_multi_elem_stoich, text)
    return text


def normalize_doi(raw: str) -> str:
    doi = (raw or "").strip()
    doi = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", doi, flags=re.I)
    return doi.strip().rstrip(".")


def normalize_orcid(raw: str | None) -> str:
    if not raw:
        return ""
    val = raw.strip()
    val = re.sub(r"^https?://orcid\.org/", "", val, flags=re.I)
    return val.strip().rstrip("/")


def _split_name_parts(name: str) -> list[str]:
    cleaned = re.sub(r"[^a-zA-Z\s]", " ", (name or "").replace("-", " ")).strip().lower()
    return [p for p in re.split(r"\s+", cleaned) if p]


def name_tokens(name: str) -> tuple[str, str]:
    """Return lowercase (first_initial_or_given, family) for flexible author matching."""
    parts = _split_name_parts(name)
    if not parts:
        return "", ""
    if len(parts) == 1:
        return "", parts[0]
    return parts[0], parts[-1]


def _given_token_matches(a: str, b: str) -> bool:
    if a == b:
        return True
    if len(a) == 1 or len(b) == 1:
        return a[0] == b[0]
    return False


def _given_tokens_match(cand_givens: list[str], tgt_givens: list[str]) -> bool:
    if not cand_givens or not tgt_givens:
        return True
    if "".join(cand_givens) == "".join(tgt_givens):
        return True
    if len(cand_givens) == len(tgt_givens):
        return all(_given_token_matches(a, b) for a, b in zip(cand_givens, tgt_givens))
    return all(_given_token_matches(a, b) for a, b in zip(cand_givens, tgt_givens))


def author_matches(candidate_name: str, target_names: Sequence[str]) -> bool:
    cand_parts = _split_name_parts(candidate_name)
    if not cand_parts:
        return False
    cand_family = cand_parts[-1]
    cand_givens = cand_parts[:-1]

    for target in target_names:
        tgt_parts = _split_name_parts(target)
        if not tgt_parts:
            continue
        if cand_parts == tgt_parts:
            return True
        tgt_family = tgt_parts[-1]
        tgt_givens = tgt_parts[:-1]
        if cand_family != tgt_family:
            continue
        if _given_tokens_match(cand_givens, tgt_givens):
            return True
    return False


def is_preprint_or_dataset(work_type: str, doi: str = "", venue: str = "") -> bool:
    """Return True if a work is a preprint or data deposit (arXiv, Zenodo, SSRN, etc.)."""
    wtype = (work_type or "").strip().lower()
    doi_l = normalize_doi(doi).lower()
    venue_l = (venue or "").strip().lower()
    if wtype in {"preprint", "dataset"}:
        return True
    if doi_l and any(doi_l.startswith(prefix) for prefix in PREPRINT_DOI_PREFIXES):
        return True
    if venue_l and any(sub in venue_l for sub in PREPRINT_VENUE_SUBSTRINGS):
        return True
    return False


def is_institutional_repo_mirror(doi: str) -> bool:
    """Return True if a DOI belongs to a known institutional repository mirror."""
    doi_l = normalize_doi(doi).lower()
    return bool(doi_l) and any(doi_l.startswith(prefix) for prefix in REPO_MIRROR_DOI_PREFIXES)


def matches_domain_keywords(title: str, domain_keywords: Sequence[str]) -> bool:
    """Return True only when explicit domain keywords are provided and match title."""
    kws = [k.strip().lower() for k in domain_keywords if k and k.strip()]
    if not kws:
        return False
    title_l = (title or "").lower()
    return any(kw in title_l for kw in kws)


def matches_exclude_keywords(title: str, exclude_keywords: Sequence[str]) -> bool:
    """Return True if any exclude keyword matches title at word boundaries (case-insensitive)."""
    if not title or not exclude_keywords:
        return False
    for kw in exclude_keywords:
        token = (kw or "").strip()
        if not token:
            continue
        prefix = r"\b" if re.match(r"^[A-Za-z0-9_]", token) else ""
        suffix = r"\b" if re.search(r"[A-Za-z0-9_]$", token) else ""
        if re.search(prefix + re.escape(token) + suffix, title, flags=re.IGNORECASE):
            return True
    return False


def count_distinct_target_pis(
    author_names: Sequence[str],
    resolved_author_ids: dict[str, dict[str, Any]] | None = None,
) -> int:
    """Estimate distinct target PIs by clustering spelling variants and distinct ORCIDs."""
    surnames = {name_tokens(n)[1] for n in author_names if name_tokens(n)[1]}
    ordered = sorted(
        [n.strip() for n in author_names if n and n.strip()],
        key=lambda s: (-len(re.sub(r"[^a-zA-Z]", "", s)), s.lower()),
    )
    clusters: list[list[str]] = []
    for name in ordered:
        placed = False
        for cl in clusters:
            if any(author_matches(name, [rep]) for rep in cl):
                cl.append(name)
                placed = True
                break
        if not placed:
            clusters.append([name])
    distinct_by_name = max(len(surnames), len(clusters))

    orcids = {
        normalize_orcid(meta.get("orcid"))
        for meta in (resolved_author_ids or {}).values()
        if isinstance(meta, dict) and normalize_orcid(meta.get("orcid"))
    }
    return max(distinct_by_name, len(orcids))


def is_multi_pi_discovery(
    author_names: Sequence[str],
    resolved_author_ids: dict[str, dict[str, Any]] | None = None,
    *,
    explicit_multi_pi: bool = False,
) -> bool:
    """Return True when discovering >=2 distinct PIs (never triggered by single-PI spelling variants)."""
    if explicit_multi_pi:
        return True
    return count_distinct_target_pis(author_names, resolved_author_ids) >= 2


def infer_pi_role(
    work_type: str,
    n_auth: int,
    oa_corr: bool,
    oa_pos: Sequence[str],
    *,
    explicit_role: str = "",
    n_insts: int | None = None,
) -> str:
    """Conservatively infer `pi_role` from work_type, authorship size, and OpenAlex correspondence."""
    if explicit_role:
        return explicit_role
    wtype = (work_type or "").strip().lower()
    if wtype == "theory+exp-collab":
        return "co-corresponding-theory" if oa_corr else "coauthor"
    if wtype in {"experiment", "architecture+exp"}:
        if n_auth <= 4 and (oa_corr or "last" in oa_pos):
            return "corresponding-lead"
        if oa_corr or "last" in oa_pos:
            return "co-corresponding-exp"
        return "coauthor"
    if wtype in {"review-perspective", "review"}:
        if n_auth <= 4 and (oa_corr or "last" in oa_pos or "first" in oa_pos):
            return "corresponding-lead"
        if oa_corr and "last" in oa_pos and n_insts == 1:
            return "corresponding-lead"
        if oa_corr:
            return "co-corresponding-review"
        return "coauthor"
    if n_auth <= 4 and (oa_corr or "last" in oa_pos or "first" in oa_pos):
        return "corresponding-lead"
    if oa_corr:
        return "co-corresponding-theory"
    return "coauthor"


def _recent_focus_sort_key(record: dict[str, Any]) -> tuple[int, int, int, str]:
    """Rank 2026+ works first (year desc, citations desc), then 2024-2025 by citations desc."""
    year = record.get("year") or 0
    cited = record.get("cited_by") or 0
    doi = record.get("doi") or ""
    if year >= 2026:
        return (0, -year, -cited, doi)
    return (1, -cited, -year, doi)


def filter_focus_works(
    works: Sequence[dict[str, Any]],
    focus_keywords: Sequence[str],
    *,
    top_cited_limit: int = 15,
    recent_limit: int = 30,
    recent_year_min: int = 2024,
) -> dict[str, Any]:
    """Filter clean works by title focus keywords and rank top-cited & recent 2024-2026 slices."""
    kws = [k.strip().lower() for k in focus_keywords if k and k.strip()]
    if not kws:
        return {
            "focus_keywords": [],
            "focus_works_count": 0,
            "top_focus_cited": [],
            "recent_focus_2024_2026": [],
        }

    matched = [
        r for r in works
        if any(kw in (r.get("title") or "").lower() for kw in kws)
    ]
    top_cited = sorted(
        matched,
        key=lambda r: (-(r.get("cited_by") or 0), -(r.get("year") or 0), r.get("doi") or ""),
    )[:top_cited_limit]
    recent = sorted(
        [r for r in matched if (r.get("year") or 0) >= recent_year_min],
        key=_recent_focus_sort_key,
    )[:recent_limit]

    def _brief(r: dict[str, Any]) -> dict[str, Any]:
        return {
            "year": r.get("year"),
            "venue": r.get("venue", ""),
            "cited_by": r.get("cited_by", 0),
            "n_authors": r.get("n_authors", 0),
            "pi_is_corr": bool(r.get("pi_is_corr", False)),
            "doi": r.get("doi", ""),
            "title": r.get("title", ""),
        }

    return {
        "focus_keywords": kws,
        "focus_works_count": len(matched),
        "top_focus_cited": [_brief(r) for r in top_cited],
        "recent_focus_2024_2026": [_brief(r) for r in recent],
    }


def is_multi_pi_coauthored(
    record: dict[str, Any],
    target_author_ids: Iterable[str] = (),
    target_author_names: Sequence[str] = (),
) -> bool:
    """Return True when >=2 distinct target author IDs or distinct target surnames match."""
    norm_target_ids = {
        aid.rsplit("/", 1)[-1].strip().lower()
        for aid in target_author_ids
        if aid and aid.strip()
    }
    matched_ids = {
        aid.rsplit("/", 1)[-1].strip().lower()
        for aid in (record.get("pi_matched_ids") or [])
        if aid and aid.strip()
    }
    matched_target_ids = (matched_ids & norm_target_ids) if norm_target_ids else matched_ids
    if len(matched_target_ids) >= 2:
        return True

    target_surnames = {
        name_tokens(t)[1]
        for t in target_author_names
        if name_tokens(t)[1]
    }
    matched_surnames: set[str] = set()
    for name in record.get("pi_matched_names") or []:
        if not name:
            continue
        _, fam = name_tokens(name)
        if fam and (not target_surnames or fam in target_surnames):
            matched_surnames.add(fam)
    return len(matched_surnames) >= 2


def count_multi_pi_coauthored(
    works: Sequence[dict[str, Any]],
    target_author_ids: Iterable[str] = (),
    target_author_names: Sequence[str] = (),
) -> int:
    """Count works coauthored by >=2 distinct target PIs."""
    return sum(
        1
        for r in works
        if is_multi_pi_coauthored(r, target_author_ids, target_author_names)
    )


def fetch_json(url: str, *, mailto: str = DEFAULT_MAILTO, retries: int = 4) -> dict[str, Any]:
    headers = {"User-Agent": f"PiCardSkill/3.0 (mailto:{mailto})"}
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if (exc.code == 429 or 500 <= exc.code < 600) and attempt < retries:
                time.sleep(1.5 * (attempt + 1) + random.uniform(0.2, 0.8))
                continue
            raise
        except Exception as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(1.0 * (attempt + 1) + random.uniform(0.2, 0.8))
                continue
            raise
    assert last_exc is not None
    raise last_exc


def extract_crossref_year(cr: dict[str, Any]) -> int | None:
    for key in ("published-print", "published-online", "issued", "created"):
        parts = (cr.get(key) or {}).get("date-parts")
        if parts and parts[0] and parts[0][0]:
            try:
                return int(parts[0][0])
            except (TypeError, ValueError):
                continue
    return None


def discover_command(args: argparse.Namespace) -> int:
    seed_dois = [normalize_doi(d) for d in args.seed_dois.split(",") if d.strip()]
    author_names = [a.strip() for a in args.author_names.split(",") if a.strip()]
    inst_keywords = [k.strip().lower() for k in args.inst_keywords.split(",") if k.strip()]
    domain_keywords = [k.strip().lower() for k in (args.domain_keywords or "").split(",") if k.strip()]
    exclude_keywords = [k.strip().lower() for k in (args.exclude_keywords or "").split(",") if k.strip()]
    focus_keywords = [k.strip().lower() for k in (getattr(args, "focus_keywords", "") or "").split(",") if k.strip()]
    include_preprints = bool(getattr(args, "include_preprints", False))
    explicit_multi_pi = bool(getattr(args, "multi_pi", False))
    extra_ids = [x.strip() for x in (args.author_ids or "").split(",") if x.strip()]
    mailto_q = urllib.parse.quote(args.mailto)

    author_ids: dict[str, dict[str, Any]] = {}
    seen_orcids: set[str] = set()
    for raw_id in extra_ids:
        short = raw_id.rsplit("/", 1)[-1]
        author_ids[f"https://openalex.org/{short}"] = {"source": "explicit-arg", "names": [], "insts": [], "orcid": ""}

    for idx, doi in enumerate(seed_dois):
        if idx > 0:
            time.sleep(0.25)
        try:
            seed_url = f"https://api.openalex.org/works/https://doi.org/{urllib.parse.quote(doi, safe='/')}?mailto={mailto_q}"
            w = fetch_json(seed_url, mailto=args.mailto)
        except Exception as exc:
            print(f"[WARN] Seed DOI OpenAlex lookup failed ({doi}): {exc}", file=sys.stderr)
            continue
        for auth in w.get("authorships", []):
            author_obj = auth.get("author") or {}
            disp = author_obj.get("display_name") or ""
            aid = author_obj.get("id") or ""
            orcid = normalize_orcid(author_obj.get("orcid"))
            if aid and author_matches(disp, author_names):
                insts = [i.get("display_name") for i in auth.get("institutions", []) if i.get("display_name")]
                entry = author_ids.setdefault(aid, {"source": doi, "names": [], "insts": [], "orcid": ""})
                if orcid:
                    entry["orcid"] = entry.get("orcid") or orcid
                    seen_orcids.add(orcid)
                if disp not in entry["names"]:
                    entry["names"].append(disp)
                for inst in insts:
                    if inst not in entry["insts"]:
                        entry["insts"].append(inst)

    # Auto-merge split OpenAlex Author IDs sharing any resolved ORCID
    for orcid in sorted(seen_orcids):
        time.sleep(0.25)
        try:
            orcid_url = (
                f"https://api.openalex.org/authors?filter=orcid:{urllib.parse.quote(orcid)}"
                f"&per-page=25&mailto={mailto_q}"
            )
            orcid_data = fetch_json(orcid_url, mailto=args.mailto)
        except Exception as exc:
            print(f"[WARN] OpenAlex ORCID lookup failed ({orcid}): {exc}", file=sys.stderr)
            continue
        for item in orcid_data.get("results", []):
            aid = item.get("id") or ""
            if not aid:
                continue
            disp = item.get("display_name") or ""
            insts: list[str] = []
            for inst in item.get("last_known_institutions") or []:
                if isinstance(inst, dict) and inst.get("display_name"):
                    insts.append(inst["display_name"])
            for aff in item.get("affiliations") or []:
                inst_obj = aff.get("institution") if isinstance(aff, dict) else None
                if isinstance(inst_obj, dict) and inst_obj.get("display_name"):
                    if inst_obj["display_name"] not in insts:
                        insts.append(inst_obj["display_name"])
            entry = author_ids.setdefault(aid, {"source": f"orcid:{orcid}", "names": [], "insts": [], "orcid": orcid})
            entry["orcid"] = entry.get("orcid") or orcid
            if disp and disp not in entry["names"]:
                entry["names"].append(disp)
            for inst in insts:
                if inst not in entry["insts"]:
                    entry["insts"].append(inst)

    if not author_ids:
        print("[ERROR] Could not resolve any OpenAlex Author ID from seed DOIs or --author-ids.", file=sys.stderr)
        return 2

    print("Resolved OpenAlex Author IDs:")
    for aid, meta in author_ids.items():
        orcid_tag = f" | orcid={meta['orcid']}" if meta.get("orcid") else ""
        print(f"  {aid} | names={meta['names']} | insts={meta['insts'][:3]}{orcid_tag}")

    all_works: dict[str, dict[str, Any]] = {}
    for aid in author_ids:
        short_id = aid.rsplit("/", 1)[-1]
        page = 1
        while page <= args.max_pages:
            url = (
                f"https://api.openalex.org/works?filter=author.id:{short_id},"
                f"publication_year:{args.year_from}-{args.year_to}&per-page=100"
                f"&sort=publication_year:desc&page={page}&mailto={mailto_q}"
            )
            data = fetch_json(url, mailto=args.mailto)
            results = data.get("results", [])
            if not results:
                break
            for w in results:
                all_works[w["id"]] = w
            if len(results) < 100:
                break
            page += 1
            time.sleep(0.3)

    clean_by_doi: dict[str, dict[str, Any]] = {}
    excluded_rows: list[dict[str, Any]] = []
    excluded_preprints_rows: list[dict[str, Any]] = []
    excluded_repo_mirrors_rows: list[dict[str, Any]] = []

    for w in all_works.values():
        doi = normalize_doi(w.get("doi") or "")
        wtype = (w.get("type") or "").lower()
        if not doi:
            continue
        venue = clean_text(((w.get("primary_location") or {}).get("source") or {}).get("display_name") or "")
        is_prep = is_preprint_or_dataset(wtype, doi, venue)
        is_mirror = is_institutional_repo_mirror(doi)
        if wtype not in VALID_TYPES and not is_prep and not is_mirror:
            continue
        title = clean_text(w.get("title") or "")
        auths = w.get("authorships", [])
        matched_auths = [
            a for a in auths
            if (a.get("author") or {}).get("id") in author_ids
            or author_matches((a.get("author") or {}).get("display_name") or "", author_names)
        ]
        pi_insts = sorted(
            set(
                i.get("display_name")
                for a in matched_auths
                for i in a.get("institutions", [])
                if i.get("display_name")
            )
        )
        all_insts = sorted(
            set(
                i.get("display_name")
                for a in auths
                for i in a.get("institutions", [])
                if i.get("display_name")
            )
        )
        inst_match = not inst_keywords or any(
            kw in inst.lower() for inst in pi_insts for kw in inst_keywords
        )
        all_inst_match = any(
            kw in inst.lower() for inst in all_insts for kw in inst_keywords
        )
        domain_match = matches_domain_keywords(title, domain_keywords)
        excluded_kw = matches_exclude_keywords(title, exclude_keywords)

        record = {
            "year": w.get("publication_year"),
            "date": w.get("publication_date"),
            "cited_by": w.get("cited_by_count", 0),
            "venue": venue,
            "title": title,
            "doi": doi,
            "type": wtype,
            "pi_is_corr": any(bool(a.get("is_corresponding")) for a in matched_auths),
            "pi_positions": [a.get("author_position") for a in matched_auths],
            "pi_matched_names": [(a.get("author") or {}).get("display_name") for a in matched_auths],
            "pi_matched_ids": [
                (a.get("author") or {}).get("id")
                for a in matched_auths
                if (a.get("author") or {}).get("id")
            ],
            "pi_insts": pi_insts,
            "n_authors": len(auths),
            "n_insts": len(all_insts),
            "all_insts": all_insts,
        }

        if not excluded_kw and (inst_match or (not pi_insts and (all_inst_match or domain_match))):
            if is_mirror:
                excluded_repo_mirrors_rows.append(record)
            elif is_prep and not include_preprints:
                excluded_preprints_rows.append(record)
            elif wtype in VALID_TYPES:
                doi_key = doi.lower()
                prev = clean_by_doi.get(doi_key)
                if prev is None or (record["cited_by"] or 0) > (prev["cited_by"] or 0):
                    clean_by_doi[doi_key] = record
            else:
                excluded_preprints_rows.append(record)
        else:
            excluded_rows.append(record)

    clean_rows = list(clean_by_doi.values())
    clean_rows.sort(key=lambda r: (-(r["year"] or 0), -(r["cited_by"] or 0), r["doi"]))

    by_year = dict(sorted(Counter(r["year"] for r in clean_rows).items()))
    known_inst_rows = [r for r in clean_rows if r["n_insts"] >= 1]
    single_inst = sum(1 for r in known_inst_rows if r["n_insts"] == 1)
    multi_inst = sum(1 for r in known_inst_rows if r["n_insts"] >= 2)
    small_team = sum(1 for r in clean_rows if r["n_authors"] <= 4)
    mid_team = sum(1 for r in clean_rows if 5 <= r["n_authors"] <= 9)
    large_team = sum(1 for r in clean_rows if r["n_authors"] >= 10)
    top_venues = Counter(r["venue"] for r in clean_rows if r["venue"]).most_common(15)

    is_multi_pi = is_multi_pi_discovery(
        author_names, author_ids, explicit_multi_pi=explicit_multi_pi
    )
    multi_pi_coauthored = (
        count_multi_pi_coauthored(clean_rows, author_ids.keys(), author_names)
        if is_multi_pi
        else None
    )
    focus_info = filter_focus_works(clean_rows, focus_keywords) if focus_keywords else None

    summary: dict[str, Any] = {
        "raw_openalex_records": len(all_works),
        "clean_doi_works": len(clean_rows),
        "excluded_preprints_and_datasets_count": len(excluded_preprints_rows),
        "excluded_repo_mirrors_count": len(excluded_repo_mirrors_rows),
        "excluded_homonym_or_off_topic": len(excluded_rows),
        "by_year": by_year,
        "known_inst_count": len(known_inst_rows),
        "single_institution_count": single_inst,
        "multi_institution_count": multi_inst,
        "small_team_le4_count": small_team,
        "mid_team_5_to_9_count": mid_team,
        "large_team_ge10_count": large_team,
        "top_venues": top_venues,
    }
    if is_multi_pi and multi_pi_coauthored is not None:
        summary["multi_pi_coauthored_count"] = multi_pi_coauthored
    if focus_info is not None:
        summary["focus_keywords"] = focus_info["focus_keywords"]
        summary["focus_works_count"] = focus_info["focus_works_count"]
        summary["top_focus_cited"] = focus_info["top_focus_cited"]
        summary["recent_focus_2024_2026"] = focus_info["recent_focus_2024_2026"]

    payload = {
        "discovered_at": date.today().isoformat(),
        "author_names": author_names,
        "resolved_author_ids": author_ids,
        "year_window": f"{args.year_from}-{args.year_to}",
        "inst_keywords": inst_keywords,
        "focus_keywords": focus_keywords,
        "include_preprints": include_preprints,
        "summary": summary,
        "clean_works": clean_rows,
        "excluded_preprints_sample": excluded_preprints_rows[:20],
        "excluded_repo_mirrors_sample": excluded_repo_mirrors_rows[:20],
        "excluded_sample": excluded_rows[:40],
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    n = max(len(clean_rows), 1)
    k_n = max(len(known_inst_rows), 1)
    print(
        f"Clean works ({args.year_from}-{args.year_to}): {len(clean_rows)} "
        f"(excluded preprints/datasets={len(excluded_preprints_rows)}, "
        f"repo_mirrors={len(excluded_repo_mirrors_rows)}, homonym/off-topic={len(excluded_rows)})"
    )
    print(f"By year: {by_year}")
    print(f"Inst: single={single_inst} ({single_inst/k_n:.1%}), multi={multi_inst} ({multi_inst/k_n:.1%}) [known={len(known_inst_rows)}]")
    print(f"Team: <=4: {small_team} ({small_team/n:.1%}) | 5-9: {mid_team} ({mid_team/n:.1%}) | >=10: {large_team} ({large_team/n:.1%})")
    if is_multi_pi and multi_pi_coauthored is not None:
        print(f"Multi-PI coauthored: {multi_pi_coauthored} / {len(clean_rows)} ({multi_pi_coauthored/n:.1%})")
    print(f"Top 10 venues: {top_venues[:10]}")
    print(f"\nTop 15 cited works:")
    for r in sorted(clean_rows, key=lambda x: -x["cited_by"])[:15]:
        print(f"  {r['year']} | {r['venue'][:32]:32s} | cit={r['cited_by']:4d} | n={r['n_authors']:2d} | {r['doi']} | {r['title'][:75]}")
    print(f"\nRecent 2024-2026 works (top 30):")
    for r in [x for x in clean_rows if (x["year"] or 0) >= 2024][:30]:
        print(f"  {r['year']} | {r['venue'][:32]:32s} | cit={r['cited_by']:3d} | n={r['n_authors']:2d} | corr={str(r['pi_is_corr']):5s} | {r['doi']} | {r['title'][:70]}")
    if focus_info is not None:
        print(f"\nFocus works ({', '.join(focus_keywords)}): {focus_info['focus_works_count']} / {len(clean_rows)}")
        print("Top 15 focus cited works:")
        for r in focus_info["top_focus_cited"]:
            print(f"  {r['year']} | {r['venue'][:32]:32s} | cit={r['cited_by']:4d} | n={r['n_authors']:2d} | {r['doi']} | {r['title'][:75]}")
        print("\nRecent 2024-2026 focus works (2026 by year+cit, 2024-2025 by cit):")
        for r in focus_info["recent_focus_2024_2026"]:
            print(f"  {r['year']} | {r['venue'][:32]:32s} | cit={r['cited_by']:3d} | n={r['n_authors']:2d} | corr={str(r['pi_is_corr']):5s} | {r['doi']} | {r['title'][:70]}")
    return 0


def resolve_output_layout(out_dir: Path, layout: str = "auto") -> tuple[Path, Path, str]:
    """Resolve ledger CSV path and raw/sources receipt directory for ZH or EN layout."""
    mode = (layout or "auto").strip().lower()
    if mode not in {"auto", "zh", "en"}:
        raise ValueError(f"Unsupported layout {layout!r}; expected auto, zh, or en")
    if mode == "auto":
        is_zh = (
            (out_dir / "论文台账.csv").exists()
            or (out_dir / "简报.md").exists()
            or (out_dir / "raw").is_dir()
            or any(part == "02_课题组" for part in out_dir.parts)
        )
        mode = "zh" if is_zh else "en"
    if mode == "zh":
        return out_dir / "论文台账.csv", out_dir / "raw", "zh"
    return out_dir / "works.csv", out_dir / "sources", "en"


def verify_command(args: argparse.Namespace) -> int:
    candidates = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
    corpus_payload = json.loads(Path(args.corpus).read_text(encoding="utf-8")) if args.corpus else {}
    oa_by_doi = {
        normalize_doi(r["doi"]).lower(): r
        for r in corpus_payload.get("clean_works", [])
        if r.get("doi")
    }
    author_names = [a.strip() for a in args.author_names.split(",") if a.strip()]
    inst_keywords = [k.strip().lower() for k in args.inst_keywords.split(",") if k.strip()]

    # Batch-fetch from Crossref in polite chunks of 9
    cr_by_doi: dict[str, dict[str, Any]] = {}
    dois = [normalize_doi(c["doi"]) for c in candidates]
    for i in range(0, len(dois), 9):
        chunk = dois[i : i + 9]
        flt = ",".join(f"doi:{d}" for d in chunk)
        url = (
            f"https://api.crossref.org/works?filter={urllib.parse.quote(flt, safe=':,')}"
            f"&rows=25&mailto={urllib.parse.quote(args.mailto)}"
        )
        try:
            data = fetch_json(url, mailto=args.mailto)
            for item in data.get("message", {}).get("items", []):
                cr_by_doi[normalize_doi(item.get("DOI", "")).lower()] = item
        except Exception as exc:
            print(f"[WARN] Crossref batch chunk failed: {exc}", file=sys.stderr)
        time.sleep(0.8)

    # Individual Crossref fallback
    for d in dois:
        if d.lower() not in cr_by_doi:
            time.sleep(1.1)
            try:
                url = f"https://api.crossref.org/works/{urllib.parse.quote(d, safe='')}?mailto={urllib.parse.quote(args.mailto)}"
                cr_by_doi[d.lower()] = fetch_json(url, mailto=args.mailto)["message"]
            except Exception as exc:
                print(f"[WARN] Crossref fallback failed for {d}: {exc}", file=sys.stderr)

    # Individual OpenAlex fallback for curated DOIs absent from discover corpus
    mailto_q = urllib.parse.quote(args.mailto)
    for d in dois:
        if d.lower() not in oa_by_doi:
            time.sleep(0.3)
            try:
                oa_url = f"https://api.openalex.org/works/https://doi.org/{urllib.parse.quote(d, safe='/')}?mailto={mailto_q}"
                w = fetch_json(oa_url, mailto=args.mailto)
                auths = w.get("authorships", [])
                matched = [
                    a for a in auths
                    if author_matches((a.get("author") or {}).get("display_name") or "", author_names)
                ]
                oa_by_doi[d.lower()] = {
                    "year": w.get("publication_year"),
                    "venue": clean_text(((w.get("primary_location") or {}).get("source") or {}).get("display_name") or ""),
                    "title": clean_text(w.get("title") or ""),
                    "doi": d,
                    "pi_is_corr": any(bool(a.get("is_corresponding")) for a in matched),
                    "pi_positions": [a.get("author_position") for a in matched],
                    "pi_insts": sorted(set(i.get("display_name") for a in matched for i in a.get("institutions", []) if i.get("display_name"))),
                    "n_authors": len(auths),
                    "n_insts": len(set(i.get("display_name") for a in auths for i in a.get("institutions", []) if i.get("display_name"))),
                    "cited_by": w.get("cited_by_count", 0),
                }
            except Exception as exc:
                print(f"[WARN] OpenAlex single lookup failed for {d}: {exc}", file=sys.stderr)

    verified_rows: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    failures: list[tuple[str, str]] = []
    today = date.today().isoformat()
    seen_dois: set[str] = set()

    for c in candidates:
        doi = normalize_doi(c["doi"])
        if doi.lower() in seen_dois:
            failures.append((doi, "Duplicate DOI in candidates"))
            continue
        seen_dois.add(doi.lower())

        cr = cr_by_doi.get(doi.lower())
        oa = oa_by_doi.get(doi.lower(), {})
        if not cr:
            failures.append((doi, "Missing from Crossref"))
            continue

        title = clean_text((cr.get("title") or [""])[0]) or oa.get("title", "")
        venue = clean_text((cr.get("container-title") or [""])[0]) or oa.get("venue", "")
        year = extract_crossref_year(cr) or oa.get("year")
        authors = [f"{a.get('given', '')} {a.get('family', '')}".strip() for a in cr.get("author", [])]
        pi_present = any(author_matches(a, author_names) for a in authors)
        if not pi_present:
            failures.append((doi, f"Target PI not found in Crossref authors: {authors[:6]}"))
            continue

        n_auth = len(authors)
        oa_corr = bool(oa.get("pi_is_corr"))
        oa_pos = oa.get("pi_positions") or []
        work_type = c["work_type"]

        pi_role = infer_pi_role(
            work_type,
            n_auth,
            oa_corr,
            oa_pos,
            explicit_role=c.get("pi_role") or "",
            n_insts=oa.get("n_insts"),
        )

        inst_verified = not inst_keywords or any(
            kw in inst.lower() for inst in oa.get("pi_insts", []) for kw in inst_keywords
        )
        src_prefix = "zotero+crossref+openalex" if c.get("in_zotero") else "crossref+openalex"

        verified_rows.append(
            {
                "year": year,
                "venue": venue,
                "title": title,
                "doi": doi,
                "pi_role": pi_role,
                "work_type": work_type,
                "topic_tag": c["topic_tag"],
                "playbook_tag": c["playbook_tag"],
                "relevance_to_me": c["relevance_to_me"],
                "verification_source": f"{src_prefix}:{today}",
            }
        )
        receipts.append(
            {
                "doi": doi,
                "crossref_status": "verified",
                "crossref_year": extract_crossref_year(cr),
                "openalex_year": oa.get("year"),
                "venue": venue,
                "title": title,
                "n_authors": n_auth,
                "pi_in_crossref_authors": pi_present,
                "openalex_inst_verified": inst_verified,
                "openalex_pi_insts": oa.get("pi_insts", []),
                "openalex_pi_is_corresponding": oa.get("pi_is_corr"),
                "openalex_pi_positions": oa_pos,
                "assigned_pi_role": pi_role,
                "openalex_cited_by": oa.get("cited_by"),
                "n_institutions": oa.get("n_insts"),
            }
        )

    verified_rows.sort(key=lambda r: (-int(r["year"] or 0), r["venue"], r["doi"]))

    out_dir = Path(args.out_dir)
    csv_path, receipt_dir, resolved_layout = resolve_output_layout(
        out_dir, getattr(args, "layout", "auto")
    )
    receipt_dir.mkdir(parents=True, exist_ok=True)

    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        writer.writerows(verified_rows)

    receipt_payload = {
        "verified_at": today,
        "layout": resolved_layout,
        "pi": args.pi_label,
        "institution": args.institution,
        "resolved_author_ids": corpus_payload.get("resolved_author_ids", {}),
        "corpus_window": corpus_payload.get("year_window", ""),
        "corpus_summary": corpus_payload.get("summary", {}),
        "curated_works_verified_count": len(verified_rows),
        "curated_works_failed_count": len(failures),
        "failures": failures,
        "curated_receipts": receipts,
    }
    receipt_path = receipt_dir / "openalex_crossref_receipt.json"
    receipt_path.write_text(
        json.dumps(receipt_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(
        f"Verified {len(verified_rows)} / {len(candidates)} DOIs; failures={len(failures)} "
        f"[layout={resolved_layout}, csv={csv_path.name}, receipt_dir={receipt_dir.name}/]"
    )
    for f in failures:
        print("  FAIL:", f, file=sys.stderr)
    return 1 if failures else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="OpenAlex + Crossref harvester/verifier for pi-card.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_disc = sub.add_parser("discover", help="Resolve OpenAlex IDs and pull clean PI corpus.")
    p_disc.add_argument("--seed-dois", required=True, help="Comma-separated canonical DOIs for PI.")
    p_disc.add_argument("--author-names", required=True, help="Comma-separated target PI name variants.")
    p_disc.add_argument("--author-ids", default="", help="Optional comma-separated explicit OpenAlex Author IDs.")
    p_disc.add_argument("--inst-keywords", required=True, help="Comma-separated affiliation substrings to keep.")
    p_disc.add_argument("--domain-keywords", default="", help="Optional fallback title keywords when inst is missing.")
    p_disc.add_argument("--exclude-keywords", default="", help="Optional word-boundary off-topic title keywords to drop.")
    p_disc.add_argument(
        "--focus-keywords",
        default="",
        help="Optional comma-separated title substrings to report top_focus_cited and recent_focus_2024_2026.",
    )
    p_disc.add_argument(
        "--include-preprints",
        action="store_true",
        help="Retain preprints/data deposits in clean_works instead of excluding them by default.",
    )
    p_disc.add_argument(
        "--multi-pi",
        action="store_true",
        help="Explicitly force multi-PI coauthorship reporting even when PIs share a surname.",
    )
    p_disc.add_argument("--year-from", type=int, default=2016)
    p_disc.add_argument("--year-to", type=int, default=2026)
    p_disc.add_argument("--max-pages", type=int, default=8)
    p_disc.add_argument("--mailto", default=DEFAULT_MAILTO)
    p_disc.add_argument("--out", required=True, help="Output JSON corpus path.")
    p_disc.set_defaults(func=discover_command)

    p_ver = sub.add_parser("verify", help="Batch-verify curated DOIs and write CSV ledger + receipt.")
    p_ver.add_argument("--candidates", required=True, help="JSON list of curated candidate dicts.")
    p_ver.add_argument("--corpus", default="", help="Optional discover JSON corpus to reuse OpenAlex stats.")
    p_ver.add_argument("--author-names", required=True, help="Comma-separated target PI name variants.")
    p_ver.add_argument("--inst-keywords", required=True, help="Comma-separated institution substrings.")
    p_ver.add_argument("--pi-label", required=True, help="Human display label for PI.")
    p_ver.add_argument("--institution", required=True, help="Human display label for institution.")
    p_ver.add_argument("--mailto", default=DEFAULT_MAILTO)
    p_ver.add_argument(
        "--layout",
        choices=("auto", "zh", "en"),
        default="auto",
        help="Output naming layout: zh (论文台账.csv + raw/), en (works.csv + sources/), or auto-detect.",
    )
    p_ver.add_argument(
        "--out-dir",
        required=True,
        help="Target group folder (auto-writes 论文台账.csv & raw/ under 02_课题组/, else works.csv & sources/).",
    )
    p_ver.set_defaults(func=verify_command)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
