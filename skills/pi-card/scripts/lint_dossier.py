#!/usr/bin/env python3
"""Human-readability, layout, GFM-alert, and DOI-integrity linter for `pi-card`.

Standalone, zero-dependency Python 3.10+ checker for `research-groups/`
documents (`<group_id>/dossier.md`, `matrix.md`, and `overview.md`).
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path
from typing import Iterable, Sequence

BANNED_JARGON = (
    "ROI",
    "护城河",
    "Moat",
    "Playbook",
    "Active Bets",
    "重仓押注",
    "重注",
    "生态位",
    "闭环",
    "一鱼多吃",
    "拼盘杠杆",
    "双轨杠杆",
    "哑铃型",
    "零摩擦",
    "落袋为安",
    "落袋",
    "升维",
    "防内卷",
    "破内卷",
    "内卷",
    "红海",
    "痛点收割",
    "赋能",
    "流量入口",
    "抢注新词条",
    "换应用壳子",
    "换壳",
    "套壳",
    "重装编队",
    "大兵团",
    "单兵",
    "铁三角",
    "组合拳",
    "底层心法",
    "叙事资产",
    "深水区",
    "避坑红线",
    "缝合打法",
    "复利复用",
    "合作筹码",
    "重资产泥潭",
    "摊薄",
    "锚点",
    "锚定",
    "沉淀",
)

LEAKED_INTERNAL_PATTERNS = (
    (re.compile(r"\bS0[1-9]\b"), "internal capability source ID (S01-S09)"),
    (re.compile(r"\bC0[1-9]\b"), "internal capability code (C01-C09)"),
    (re.compile(r"U\+P"), "internal evidence shorthand (U+P)"),
    (re.compile(r"\bLBYST5JI\b"), "Zotero internal collection key"),
    (
        re.compile(r"\b(?:corresponding-lead|co-corresponding-exp|co-corresponding-theory|co-corresponding-review|coauthor)\b"),
        "raw works.csv enum in prose",
    ),
    (re.compile(r"\.json\b"), "raw JSON filename in visible prose"),
    (
        re.compile(r"trajectory_and_playbook_draft\.md|view-report\.md|capability-table\.md"),
        "internal workspace filename in visible prose",
    ),
    (re.compile(r"Zotero[\\/]storage|C:\\Users\\", re.IGNORECASE), "local filesystem/Zotero storage path"),
)

DOI_URL_RE = re.compile(r"https?://doi\.org/(10\.\d{4,9}/[^\s\)\]>\"'`]+)", re.IGNORECASE)
BARE_DOI_RE = re.compile(r"\b10\.\d{4,9}/[^\s\)\]>\"'`]+", re.IGNORECASE)
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
BOLD_SPAN_RE = re.compile(r"\*\*([^*]+)\*\*")
NESTED_BRACKET_RE = re.compile(r"\[[^\]]*\([^\)]*\)[^\]]*\]")
PAREN_ASIDE_RE = re.compile(r"[（(]([^（）()]{36,})[）)]")
RAW_PAREN_RE = re.compile(r"[（(]([^（）()]+)[）)]")
DOI_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(https?://doi\.org/[^)]+\)", re.IGNORECASE)
DOI_TOKEN_RE = re.compile(r"\x00DOI:([^\x00]+)\x00")
GFM_ALERT_RE = re.compile(r"^>\s*\[!([A-Za-z0-9_-]+)\](.*)$")
ALLOWED_GFM_ALERTS = frozenset({"NOTE", "TIP", "IMPORTANT", "WARNING", "CAUTION"})
ORDERED_ITEM_RE = re.compile(r"^(\s*)\d+\.\s+")
UNORDERED_ITEM_RE = re.compile(r"^(\s*)[-*+]\s+")
FENCE_RE = re.compile(r"^(?:`{3,}|~{3,})")

MAX_YAML_LINES = 16
MAX_VISIBLE_LINE_CHARS = 135
MAX_PROSE_LINE_CHARS = 280
MAX_TABLE_CELL_CHARS = 65
MAX_BOLD_CHARS = 22
MAX_PROSE_BOLD_CHARS = 32
MAX_PAREN_ASIDE_CHARS = 45
MAX_PAREN_CITATION_CHARS = 65
MIN_H3_IN_DOSSIER = 4
MIN_PROSE_PARAGRAPHS_IN_OVERVIEW = 2
MIN_PROSE_PARAGRAPH_CHARS = 40


def strip_markdown_visible(line: str) -> str:
    text = re.sub(r"^\s*(?:>\s*)+", "", line)
    text = MD_LINK_RE.sub(r"\1", text)
    text = text.replace("**", "").replace("`", "")
    text = re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", text)
    return text.strip()


def is_pure_citation_aside(tokenized_aside: str) -> bool:
    if not DOI_TOKEN_RE.search(tokenized_aside):
        return False
    remainder = DOI_TOKEN_RE.sub("", tokenized_aside)
    return re.sub(r"[\s;；、,，·]+", "", remainder) == ""


def load_works_dois(csv_path: Path) -> set[str]:
    dois: set[str] = set()
    if not csv_path.is_file():
        return dois
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            doi = (row.get("doi") or "").strip().lower()
            if doi:
                dois.add(doi)
    return dois


def split_frontmatter(lines: list[str]) -> tuple[list[str], list[str], int]:
    if lines and lines[0].strip() == "---":
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                return lines[1:idx], lines[idx + 1 :], idx + 2
    return [], lines, 1


def split_footer(
    body_lines: list[str], start_lineno: int
) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    main_lines: list[tuple[int, str]] = []
    footer_lines: list[tuple[int, str]] = []
    in_footer = False
    for offset, line in enumerate(body_lines):
        lineno = start_lineno + offset
        if re.match(r"^##\s+\d+\.\s*(?:资料来源|维护与边界说明)", line.strip()):
            in_footer = True
        if in_footer:
            footer_lines.append((lineno, line))
        else:
            main_lines.append((lineno, line))
    return main_lines, footer_lines


def check_document(path: Path, *, label: str, kind: str, valid_dois: set[str]) -> list[str]:
    issues: list[str] = []
    raw_text = path.read_text(encoding="utf-8")
    lines = raw_text.splitlines()
    yaml_lines, body_lines, body_start = split_frontmatter(lines)

    # Full-file checks: privacy & GFM 5-type alert compatibility
    in_fence_global = False
    for idx, line in enumerate(lines, start=1):
        if re.search(r"Zotero[\\/]storage|C:\\Users\\", line, re.IGNORECASE):
            issues.append(f"{label}:L{idx}: forbidden local storage/user path")
        s_line = line.strip()
        if FENCE_RE.match(s_line):
            in_fence_global = not in_fence_global
            continue
        if in_fence_global:
            continue
        alert_m = GFM_ALERT_RE.match(s_line)
        if alert_m:
            kind_tok = alert_m.group(1).upper()
            tail = alert_m.group(2).strip()
            if kind_tok not in ALLOWED_GFM_ALERTS:
                issues.append(
                    f"{label}:L{idx}: unsupported alert `[!{alert_m.group(1)}]` (use NOTE/TIP/IMPORTANT/WARNING/CAUTION)"
                )
            elif tail:
                issues.append(
                    f"{label}:L{idx}: GFM alert `[!{alert_m.group(1)}]` must be on its own line without trailing `{tail[:20]}`"
                )

    if kind in {"dossier", "overview"}:
        if not yaml_lines:
            issues.append(f"{label}: missing YAML frontmatter")
        else:
            if len(yaml_lines) > MAX_YAML_LINES:
                issues.append(
                    f"{label}: YAML frontmatter has {len(yaml_lines)} lines (max {MAX_YAML_LINES})"
                )
            if not any(line.strip() == "not_scientific_evidence: true" for line in yaml_lines):
                issues.append(f"{label}: YAML missing `not_scientific_evidence: true`")

    main_lines, _footer_lines = split_footer(body_lines, body_start)

    h2_headings = [(ln, text.strip()) for ln, text in main_lines if text.strip().startswith("## ")]
    h3_headings = [(ln, text.strip()) for ln, text in main_lines if text.strip().startswith("### ")]
    if kind in {"dossier", "overview"}:
        if not h2_headings or not h2_headings[0][1].startswith("## 速览"):
            issues.append(f"{label}: first H2 must be `## 速览` (30-second overview first)")
        else:
            first_h2_ln = h2_headings[0][0]
            for ln, text in main_lines:
                if ln < first_h2_ln and text.strip().startswith(">"):
                    issues.append(f"{label}:L{ln}: remove top disclaimer callout above `## 速览`")
                    break
        if len(h3_headings) < MIN_H3_IN_DOSSIER:
            issues.append(
                f"{label}: only {len(h3_headings)} H3 subheadings (min {MIN_H3_IN_DOSSIER} for scannability)"
            )

    max_cols = 4 if kind in {"dossier", "overview"} else 5
    ordered_group: list[int] | None = None
    in_fence = False
    prose_paragraph_count = 0

    def flush_ordered_group() -> None:
        nonlocal ordered_group
        if ordered_group is not None and ordered_group[2] == 1:
            issues.append(
                f"{label}:L{ordered_group[0]}: single-child nested bullet under numbered item (merge cleanly or use a table)"
            )
        ordered_group = None

    for ln, raw_line in main_lines:
        stripped = raw_line.strip()
        if FENCE_RE.match(stripped):
            flush_ordered_group()
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        if not stripped or stripped.startswith("#") or stripped == "---":
            if stripped.startswith("#") or stripped == "---":
                flush_ordered_group()
            continue

        if GFM_ALERT_RE.match(stripped):
            flush_ordered_group()
            continue

        # Nested unordered-under-ordered list indentation & single-child check
        om = ORDERED_ITEM_RE.match(raw_line)
        um = UNORDERED_ITEM_RE.match(raw_line)
        is_blockquote = stripped.startswith(">")
        is_list_item = bool(om or um)

        if om:
            flush_ordered_group()
            ordered_group = [ln, len(om.group(1).expandtabs(4)), 0]
        elif um and ordered_group is not None:
            u_indent = len(um.group(1).expandtabs(4))
            if u_indent > ordered_group[1]:
                if 0 < (u_indent - ordered_group[1]) < 4:
                    issues.append(
                        f"{label}:L{ln}: nested bullet under numbered item indented by {u_indent - ordered_group[1]} spaces (use 4 spaces / 1 Tab)"
                    )
                ordered_group[2] += 1
            else:
                flush_ordered_group()
        elif not raw_line.startswith(" ") and not raw_line.startswith("\t"):
            flush_ordered_group()

        for term in BANNED_JARGON:
            if term in stripped:
                issues.append(f"{label}:L{ln}: banned non-domain jargon `{term}`")

        visible_without_urls = MD_LINK_RE.sub(r"\1", stripped)
        if BARE_DOI_RE.search(visible_without_urls):
            issues.append(f"{label}:L{ln}: bare DOI string visible in prose/table (use clickable short link)")

        for pattern, desc in LEAKED_INTERNAL_PATTERNS:
            if pattern.search(visible_without_urls):
                issues.append(f"{label}:L{ln}: leaked {desc}")

        if NESTED_BRACKET_RE.search(visible_without_urls):
            issues.append(f"{label}:L{ln}: nested bracket pattern breaks reading flow")

        bold_limit = MAX_BOLD_CHARS if is_list_item else MAX_PROSE_BOLD_CHARS
        for m in BOLD_SPAN_RE.finditer(visible_without_urls):
            span = m.group(1).strip()
            if len(span) > bold_limit:
                issues.append(
                    f"{label}:L{ln}: bold span too long ({len(span)} > {bold_limit} chars): `{span[:20]}...`"
                )

        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
                continue
            if len(cells) > max_cols:
                issues.append(
                    f"{label}:L{ln}: table has {len(cells)} columns (max {max_cols} for {kind})"
                )
            for col_idx, cell in enumerate(cells, start=1):
                vis_cell = strip_markdown_visible(cell)
                if len(vis_cell) > MAX_TABLE_CELL_CHARS:
                    issues.append(
                        f"{label}:L{ln}: table col {col_idx} too long ({len(vis_cell)} > {MAX_TABLE_CELL_CHARS} visible chars)"
                    )
        else:
            vis_line = strip_markdown_visible(stripped)
            line_limit = MAX_VISIBLE_LINE_CHARS if is_list_item else MAX_PROSE_LINE_CHARS
            if len(vis_line) > line_limit:
                kind_lbl = "bullet" if is_list_item else "prose/alert paragraph"
                issues.append(
                    f"{label}:L{ln}: {kind_lbl} too long ({len(vis_line)} > {line_limit} visible chars)"
                )
            if not is_list_item and not is_blockquote and len(vis_line) >= MIN_PROSE_PARAGRAPH_CHARS:
                prose_paragraph_count += 1

            tokenized = DOI_MD_LINK_RE.sub(lambda m: f"\x00DOI:{m.group(1)}\x00", stripped)
            tokenized = MD_LINK_RE.sub(r"\1", tokenized)
            for raw_m in RAW_PAREN_RE.finditer(tokenized):
                tok_aside = raw_m.group(1)
                vis_aside = DOI_TOKEN_RE.sub(r"\1", tok_aside).replace("**", "").replace("`", "").strip()
                aside_limit = (
                    MAX_PAREN_CITATION_CHARS
                    if is_pure_citation_aside(tok_aside)
                    else MAX_PAREN_ASIDE_CHARS
                )
                if len(vis_aside) > aside_limit:
                    issues.append(
                        f"{label}:L{ln}: parenthetical aside too long ({len(vis_aside)} > {aside_limit} chars)"
                    )

    flush_ordered_group()

    if kind == "overview" and prose_paragraph_count < MIN_PROSE_PARAGRAPHS_IN_OVERVIEW:
        issues.append(
            f"{label}: overview has only {prose_paragraph_count} narrative prose paragraph(s) (min {MIN_PROSE_PARAGRAPHS_IN_OVERVIEW}; avoid pure bullet-wall overview)"
        )

    if valid_dois:
        for idx, line in enumerate(lines, start=1):
            for match in DOI_URL_RE.finditer(line):
                doi = match.group(1).rstrip(".,);").lower()
                if doi not in valid_dois:
                    issues.append(f"{label}:L{idx}: DOI `{doi}` not found in works.csv")

    return issues


def _find_csv(group_dir: Path) -> Path:
    for name in ("论文台账.csv", "works.csv"):
        p = group_dir / name
        if p.is_file():
            return p
    return group_dir / "论文台账.csv"


def _find_dossier(group_dir: Path) -> Path | None:
    for name in ("简报.md", "dossier.md"):
        p = group_dir / name
        if p.is_file():
            return p
    return None


def check_groups_root(groups_root: Path) -> tuple[int, list[str]]:
    if not groups_root.is_dir():
        return 0, [f"groups root not found: {groups_root}"]

    all_issues: list[str] = []
    all_dois: set[str] = set()
    checked_count = 0

    for child in sorted(groups_root.iterdir(), key=lambda p: p.name.casefold()):
        if not child.is_dir() or child.name.startswith(".") or child.name.startswith("_"):
            continue
        works_dois = load_works_dois(_find_csv(child))
        all_dois.update(works_dois)
        dossier = _find_dossier(child)
        if dossier is not None:
            checked_count += 1
            rel = dossier.relative_to(groups_root).as_posix()
            all_issues.extend(check_document(dossier, label=rel, kind="dossier", valid_dois=works_dois))

    for matrix_name in ("跨组热点矩阵.md", "matrix.md"):
        matrix = groups_root / matrix_name
        if matrix.is_file():
            checked_count += 1
            all_issues.extend(check_document(matrix, label=matrix_name, kind="matrix", valid_dois=all_dois))
            break

    for overview_name in ("全局认知综述.md", "overview.md"):
        overview = groups_root / overview_name
        if overview.is_file():
            checked_count += 1
            all_issues.extend(check_document(overview, label=overview_name, kind="overview", valid_dois=all_dois))
            break

    return checked_count, all_issues


def check_target(target: Path) -> tuple[int, list[str]]:
    """Audit a single dossier/matrix/overview file, a single group directory, or a groups root."""
    resolved = target.expanduser().resolve()
    if not resolved.exists():
        return 0, [f"target path not found: {resolved}"]

    if resolved.is_file():
        lower_name = resolved.name.casefold()
        if lower_name in {"matrix.md", "overview.md", "跨组热点矩阵.md", "全局认知综述.md"}:
            all_dois: set[str] = set()
            for child in sorted(resolved.parent.iterdir(), key=lambda p: p.name.casefold()):
                if child.is_dir() and not child.name.startswith(".") and not child.name.startswith("_"):
                    all_dois.update(load_works_dois(_find_csv(child)))
            doc_kind = "matrix" if lower_name in {"matrix.md", "跨组热点矩阵.md"} else "overview"
            return 1, check_document(resolved, label=resolved.name, kind=doc_kind, valid_dois=all_dois)
        works_dois = load_works_dois(_find_csv(resolved.parent))
        label = f"{resolved.parent.name}/{resolved.name}" if resolved.parent.name else resolved.name
        return 1, check_document(resolved, label=label, kind="dossier", valid_dois=works_dois)

    dossier = _find_dossier(resolved)
    if dossier is not None:
        works_dois = load_works_dois(_find_csv(resolved))
        return 1, check_document(dossier, label=f"{resolved.name}/{dossier.name}", kind="dossier", valid_dois=works_dois)

    for sub_name in ("02_课题组", "research-groups"):
        sub = resolved / sub_name
        if sub.is_dir():
            return check_groups_root(sub)

    return check_groups_root(resolved)


def check_targets(targets: Sequence[Path]) -> tuple[int, list[str]]:
    total_checked = 0
    all_issues: list[str] = []
    for target in targets:
        checked, issues = check_target(target)
        total_checked += checked
        all_issues.extend(issues)
    return total_checked, all_issues


def parse_args(argv: Iterable[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit human readability, GFM alerts, layout budgets, and DOI links for pi-card."
    )
    parser.add_argument(
        "targets",
        nargs="*",
        type=Path,
        help="Optional dossier.md/matrix.md/overview.md file(s), single group directory, or research-groups root.",
    )
    parser.add_argument(
        "--groups-root",
        type=Path,
        default=None,
        help="Path to the research-groups directory containing <group_id>/dossier.md, matrix.md, and overview.md.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    if not args.targets and args.groups_root is None:
        parser.error("Provide at least one target path or --groups-root.")
    return args


def main(argv: Iterable[str] | None = None) -> int:
    args = parse_args(argv)
    checked = 0
    issues: list[str] = []
    if args.groups_root is not None:
        c, iss = check_groups_root(args.groups_root.expanduser().resolve())
        checked += c
        issues.extend(iss)
    if args.targets:
        c, iss = check_targets(args.targets)
        checked += c
        issues.extend(iss)
    if issues:
        print(f"[FAIL] Checked {checked} document(s); found {len(issues)} issue(s):", file=sys.stderr)
        for item in issues:
            print(f"  - {item}", file=sys.stderr)
        return 1
    print(f"[OK] Checked {checked} human-facing pi-card document(s); 0 issues.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
