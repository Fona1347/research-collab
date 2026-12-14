# Human Readability & Layout Spec (`pi-card` v3.1)

## 1. Two-Plane Separation & Three Reading Archetypes

- **Ledger Plane (`论文台账.csv` + `raw/`, or `works.csv` + `sources/`)**: Owns exact cleaning counts, full curated DOI lists, Zotero item keys, API receipts, and technical caveats.
- **Reading Plane**: Written strictly for human researchers; never dump raw audit logs, competing denominators, or top legal disclaimer walls into the main body. Match structure to document role:
  - **Group Card (`简报.md` / `dossier.md`)**: 2-minute quick-scan profile (compact bullets + narrow tables + 8–15 milestone citations).
  - **Cross-Group Matrix (`跨组热点矩阵.md` / `matrix.md`)**: 1-page comparison table (3 pillar tables for 8–15+ groups) + short hotspot convergence cards.
  - **Global Landscape Overview (`全局认知综述.md` / `overview.md`)**: 5-minute narrative cognitive review (flowing prose paragraphs, optional `mermaid` architecture diagram, compact decision tables, all 5 GFM alert types; avoid bullet walls).

## 2. Structural & Typography Budgets (Enforced by `scripts/lint_dossier.py`)

| Dimension | Hard Limit / Rule |
|---|---|
| Dual filename detection (v3.1) | Auto-detects ZH (`02_课题组/`, `简报.md`, `论文台账.csv`, `跨组热点矩阵.md`, `全局认知综述.md`) and EN (`research-groups/`, `dossier.md`, `works.csv`, `matrix.md`, `overview.md`) |
| YAML frontmatter (`dossier` / `overview`) | `<= 16` lines; must include `not_scientific_evidence: true` |
| First `##` section (`dossier` / `overview`) | Must be `## 速览` (30-second overview first); zero `>` disclaimer blocks above it |
| `###` subheadings (`dossier` / `overview`) | At least 4 `###` headings so editors/Obsidian can fold and outline cleanly |
| Visible bullet item length | `<= 135` visible chars (keeps quick-scan lists punchy) |
| Visible narrative prose / GFM alert length | `<= 280` visible chars (after stripping leading `> ` markers and collapsing markdown links) |
| Narrative prose guard (`overview` only) | Must contain at least 2 narrative prose paragraphs (`>= 40` visible chars, non-list/non-table/non-alert) so overviews never regress into pure bullet walls |
| Fenced code blocks (` ``` `) | Exempt from prose/table/bracket length checks (supports `mermaid` / `text` diagrams cleanly; privacy path scan still runs globally) |
| Table columns & cell length | `dossier` / `overview` `<= 4` cols; `matrix` `<= 5` cols; every cell `<= 65` visible chars (target `<= 55`) |
| Bold spans (`**...**`) | Bullet lead-ins `<= 22` chars (target `<= 20 字`); prose/alert highlight spans `<= 32` chars |
| Parenthetical hygiene | No nested `[()]` patterns; non-citation prose asides `<= 45` chars; pure DOI short-citation groups `<= 65` chars |
| Nested lists | Indent unordered items under numbered items by 4 spaces (1 Tab); forbid single-child nested bullets (`1. ...\n    - only 1 child`) |
| GFM alert syntax | Only `NOTE`, `TIP`, `IMPORTANT`, `WARNING`, `CAUTION` on its own line (`> [!NOTE]`); forbid Obsidian-only `[!info]` or `-`/`+` fold modifiers; never stack consecutively or nest |
| Footer split | Recognizes both `## N. 资料来源...` and `## N. 维护与边界说明` |
| Single-file linting | Run `lint_dossier.py <path/to/file.md>` (or group folder) during parallel work; run `--groups-root` for full library checks |

## 3. Citation & Terminology Hygiene

- **Zero naked DOIs in prose/tables**: Write `[Author et al., Venue Year](https://doi.org/...)` (or `[Venue Year](https://doi.org/...)`). Every linked DOI is verified 100% against `论文台账.csv` / `works.csv`.
- **Selective citations**: Cite 8–15 milestone papers in a single group card; leave the full 20–35 paper ledger in CSV.
- **Zero leaked internal codes/paths** above footer: No `S01`–`S09`, `C01`–`C09`, `U+P`, Zotero collection keys, raw CSV enum strings (`corresponding-lead`, `co-corresponding-exp`, `co-corresponding-theory`, `co-corresponding-review`, `coauthor`), `.json` filenames, draft filenames, or local filesystem paths.
- **Zero non-domain commercial/internet/warfare jargon**: Avoid `ROI`, `护城河`, `Moat`, `Playbook`, `Active Bets`, `重仓押注`, `生态位`, `闭环`, `一鱼多吃`, `拼盘杠杆`, `哑铃型`, `零摩擦`, `落袋为安`, `升维`, `防内卷`, `红海`, `痛点收割`, `赋能`, `流量入口`, `换壳/套壳`, `重装编队/大兵团/单兵`, `组合拳`, `底层心法`, `叙事资产`, `深水区`, `避坑红线`, `缝合打法`, `锚点`, `沉淀`.

## 4. Anti-Patch Rework Discipline

When fact-checking uncovers an exception or boundary caveat:
- **DO**: Rewrite the sentence cleanly OR move the technical caveat to `raw/` (`sources/`) and keep the main prose accurate and natural.
- **DO NOT**: Append stacked parenthetical disclaimers onto an existing sentence, and do not repeat the same warning more than once across the document.
