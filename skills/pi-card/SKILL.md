---
name: pi-card
description: >-
  Build and maintain high-readability, DOI-verified research group (PI) dossiers,
  cross-group matrices, and narrative landscape overviews with strict separation
  between the machine audit ledger (`论文台账.csv`/`raw/` or `works.csv`/`sources/`)
  and the human-facing reading layer (`简报.md`/`跨组热点矩阵.md`/`全局认知综述.md`
  or `dossier.md`/`matrix.md`/`overview.md`). Disambiguates OpenAlex/Crossref
  corpora (excluding homonyms, preprints, and institutional mirrors), optionally
  reconciles local Zotero collections, verifies 100% of curated DOIs, compares
  against local researcher/lab baselines, and enforces automated human-readability
  linting (zero business jargon, zero naked DOIs in prose, prose vs bullet budgets,
  GFM-compatible alerts). Use whenever the user asks to profile a PI or research
  group, build a 课题组卡/脉络卡, map frontier labs' trajectories and publication
  patterns, or update a cross-group matrix or global landscape overview.
---

# Research Group Dossier Workflow (`pi-card` v3.1)

Create and maintain durable, human-readable **research group cards** plus cross-group syntheses backed by a **100% DOI-verified factual ledger**.

---

## 1. Core Architecture: Two-Plane Separation & Three Reading Archetypes

Never mix machine-audit noise into human reading prose. Every group library strictly separates two planes and distinguishes three reading-plane document archetypes:

| Plane | Files (ZH `02_课题组/` / EN `research-groups/`) | Audience & Writing Standard |
|---|---|---|
| **Reading Plane — Group Card** | `简报.md` / `dossier.md` | 2-minute quick scan card. Concise bullets (`<=135` chars), narrow tables (`<=4` cols), 8–15 milestone citations, `> [!NOTE]` footer. |
| **Reading Plane — Matrix** | `跨组热点矩阵.md` / `matrix.md` | 1-page cross-group comparison. 3 role-grouped tables (`<=5` cols), compact hotspot convergence cards, transferable patterns. |
| **Reading Plane — Global Overview** | `全局认知综述.md` / `overview.md` | 5-minute narrative cognitive review. Flowing prose paragraphs (`<=280` chars, zero bullet walls), optional `mermaid` architecture diagram, decision tables, all 5 GFM alert types (`IMPORTANT`/`WARNING`/`CAUTION`/`TIP`/`NOTE`). |
| **Ledger Plane (Audit)** | `论文台账.csv` + `raw/` (or `works.csv` + `sources/`) | 100% API-verified DOIs, homonym-filtered corpus counts, Zotero reconciliation receipts, public faculty notes. Never dumped raw into prose. |

Detailed specs live in:
- [readability-spec.md](./references/readability-spec.md) — banned jargon list, prose vs bullet budgets, GFM 5-type alerts, anti-patch rework discipline.
- [verification-playbook.md](./references/verification-playbook.md) — OpenAlex ORCID/ID disambiguation, Crossref polite batching, dual-layout verify, homonym exclusion, role conservatism, Zotero privacy rules.

---

## 2. Supported Directory Layouts (Dual ZH / EN Auto-Detected)

Both scripts (`fetch_group_works.py` and `lint_dossier.py`) automatically detect and support both layouts:

### Layout A — Chinese 2-Level Workspace

```text
02_课题组/
├── 全局认知综述.md                  # Narrative landscape review (from templates/overview.md)
├── 跨组热点矩阵.md                  # Cross-group comparison matrix (from templates/matrix.md)
├── README.md                        # Local workspace conventions
└── <机构_PI名>/                     # e.g., 浙大_洪子健/、伯克利_Salahuddin/
    ├── 简报.md                      # Human-facing 2-min card (from templates/dossier.md)
    ├── 论文台账.csv                 # 10-column DOI-verified representative ledger
    └── raw/
        ├── openalex_crossref_receipt.json
        ├── faculty_profile_notes.md
        └── zotero_collection_export.json   # Optional
```

> [!IMPORTANT]
> Follow the local workspace guide. The optional `Landscape` convention below applies only to workspaces that provide these scripts and index files. Use the existing language layout and never add a parallel English root to a Chinese library.

### Layout B — Classic English Workspace (`research-groups/`)

```text
research-groups/
├── overview.md                      # Narrative landscape review
├── matrix.md                        # Cross-group comparison matrix
└── <inst>_<pi-slug>/                # Stable lowercase ASCII slug, NO date prefix
    ├── dossier.md
    ├── works.csv
    └── sources/
        ├── openalex_crossref_receipt.json
        └── faculty_profile_notes.md
```

---

## 3. End-to-End Execution Procedure (Ledger First, Reading Plane Second)

### Stage 1 — Resolve Identity, Scaffold & Harvest Ledger

1. **Cold-Start & Verify PI Identity**: In `Landscape`, read `INDEX.json` first to check existing cards. Confirm current affiliation, title, and 2–3 canonical seed DOIs (or ORCID) via public web search before querying APIs. Never guess titles or affiliations.
2. **Scaffold Target Directory**: Use the existing group folder or create one in the selected layout. In a configured `Landscape` workspace, follow its guide and run `python -B tools/workspace/new_item.py 课题组 --name <机构_PI名> --pi "<PI>" --inst "<机构>"` (creates `02_课题组/<机构_PI名>/{简报.md, 论文台账.csv, raw/}`).
3. **Optional Zotero Harvest**: If the user specifies a local Zotero collection, export metadata via `zotero-mcp` into `raw/zotero_collection_export.json` (or `sources/` in EN layout) + notes. Never copy paywalled PDF full text and never write local Zotero storage/profile filesystem paths.
4. **Pull & Disambiguate External Corpus**: Run [`scripts/fetch_group_works.py`](./scripts/fetch_group_works.py) `discover`:
   ```powershell
   python "<skill_dir>/scripts/fetch_group_works.py" discover `
     --seed-dois "10.xxxx/aaa,10.xxxx/bbb" `
     --author-names "Long-Qing Chen" `
     --inst-keywords "pennsylvania state,penn state" `
     --focus-keywords "ferroelectric,phase-field,polar" `
     --year-from 2016 --year-to 2026 `
     --out "<scratch>/corpus.json"
   ```
   - **Peer-Reviewed Conference Coverage**: `VALID_TYPES` includes `conference-paper` alongside `proceedings-article`, `article`, `review`, `letter`, and `editorial`, capturing IEEE/ACM IEDM, VLSI, IRPS, ISCAS, DAC, and DATE proceedings automatically.
   - **ORCID Auto-Merge & Polite OpenAlex Pacing**: Seed authorships with ORCID trigger `/authors?filter=orcid:...` with `mailto=` and `0.25s` pacing to merge split Author IDs automatically.
   - **Automatic Preprint, Dataset & Repo-Mirror Filtering**: Excludes preprints/datasets (`arXiv`, `Zenodo`, `SSRN`, `Research Square`, `ChemRxiv`, `bioRxiv/medRxiv`) and institutional repository DOI mirrors (`10.17863/cam.`, `10.34734/fzj-`, `10.18154/rwth-`, `10.14279/`) by default, logging counts separately in `summary`.
   - **Strict Homonym, Focus-Keyword & Multi-PI Guards**: Opt-in `--domain-keywords` fallback (empty evaluates `False`), word-boundary `--exclude-keywords`, exact full given-name matching in `author_matches()`, `--focus-keywords` subfield slicing, and distinct-PI `multi_pi_coauthored_count` reporting.
5. **Curate & Batch-Verify Ledger (`论文台账.csv` / `works.csv`)**: Select **20–35** representative works spanning classic landmarks, top-cited papers, and 2024–2026 active frontier works. Run `fetch_group_works.py verify`:
   - `--layout auto` (default) automatically writes `论文台账.csv` + `raw/openalex_crossref_receipt.json` whenever `--out-dir` sits under `02_课题组/` or contains `论文台账.csv`/`简报.md`/`raw/`, and writes `works.csv` + `sources/openalex_crossref_receipt.json` otherwise (override explicitly via `--layout zh|en`).
   - Strips Crossref HTML markup without mangling prose numbers (`of 4.8-V`, `An 8-bit`, `A 619`), verifies PI authorship & affiliation, and assigns conservative `pi_role` (`corresponding-lead` / `co-corresponding-review` for reviews).
6. **Write `faculty_profile_notes.md`**: Save verified public biography, OpenAlex Author IDs, homonym exclusions, and `pi_role` rules inside `raw/` (or `sources/`).

### Stage 2 — Author Human-Facing Reading Plane

Replace template link placeholders with actual relative paths. Use the group folder for `<group_id>` or `<group_N>`, and the matching layout for `<card_filename>` (简报.md or dossier.md), `<matrix_filename>` (跨组热点矩阵.md or matrix.md), `<ledger_filename>` (论文台账.csv or works.csv) and `<evidence_dir>` (raw or sources). Verify each link against the generated files and omit unavailable optional links.

1. **Read Local Baseline (Read-Only)**: Use authorized local researcher or lab baselines for Section 4. If unavailable, mark local relevance as unknown.
2. **Draft Group Card (`简报.md` / `dossier.md`)** from [`templates/dossier.md`](./templates/dossier.md):
   - YAML frontmatter `<= 16` lines with `not_scientific_evidence: true`; start immediately with `## 速览` (zero `>` blocks above it); `>= 4` `###` headings.
   - Short bullets (`<= 135` visible chars), bold lead-ins `<= 20` chars (`MAX_BOLD_CHARS = 22`), narrow tables (`<= 4` cols, cells `<= 65` chars), 4-space nested lists (never single-child nested bullets), 8–15 clickable milestone citations `[Venue Year](https://doi.org/...)`, and footer `> [!NOTE]` block.
3. **Update Cross-Group Matrix (`跨组热点矩阵.md` / `matrix.md`)** from [`templates/matrix.md`](./templates/matrix.md): Keep tables `<= 5` cols; organize 8–15+ groups into 3 concise role-grouped pillar tables + hotspot convergence radar + transferable research methods.
4. **Update Global Overview (`全局认知综述.md` / `overview.md`)** from [`templates/overview.md`](./templates/overview.md): Write as a **narrative cognitive review** (`<= 280` visible chars per prose/alert paragraph, zero bullet walls, optional `mermaid` flowchart, compact decision tables, strategic GFM 5-type alerts `IMPORTANT`/`WARNING`/`CAUTION`/`TIP`/`NOTE`).

### Stage 3 — Dual-Track Verification (Mandatory Before Delivery)

Run automated checks and resolve every failure cleanly (rewrite prose or move technical caveats to `raw/`/`sources/` — never slap parenthetical disclaimer patches onto sentences):

```powershell
# 1a. Single-group or single-file lint (ideal for parallel workers; supports ZH & EN filenames)
python -B "<skill_dir>/scripts/lint_dossier.py" "<groups_root>/<group_dir>/简报.md"

# 1b. Full library lint (all group cards + matrix + overview)
python -B "<skill_dir>/scripts/lint_dossier.py" --groups-root "<groups_root>"

# 2. Only if the workspace supplies these tools and permits index updates, run from its root
python -B tools/workspace/check_group_readability.py
python -B tools/workspace/build_index.py --write
python -B tools/workspace/build_index.py --check
```

Acceptance requires:
- `论文台账.csv` / `works.csv`: 100% Crossref+OpenAlex verified DOIs, 0 failures, 0 duplicates, 0 HTML residue.
- `lint_dossier.py` and any required local readability check: exit 0, 0 readability/jargon/layout/DOI-orphan issues.
- In indexed workspaces, `build_index.py --check`: exit 0 (syncing `INDEX.md`, `INDEX.json`, and `00_INDEX.html`), zero unintended touches outside task scope, zero local Zotero storage path leaks.
