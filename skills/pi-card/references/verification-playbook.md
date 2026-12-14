# Bibliographic Verification Playbook (`pi-card`)

## 1. Author Disambiguation (Preventing Homonym Contamination)

Common Chinese and Western researcher names frequently collide in OpenAlex and Zotero. Never trust a single unfiltered author query:

1. **Anchor on Seed DOIs & ORCID Auto-Merge (v3.0)**: Start from 2–4 verified seminal papers spanning the PI's career (early + recent). Whenever a matched seed authorship exposes `author.orcid`, `fetch_group_works.py discover` automatically queries OpenAlex `/authors?filter=orcid:<orcid>&mailto=<mailto>` (with `0.25s` polite sleep) to collect and merge split OpenAlex Author IDs sharing that ORCID.
2. **Strict Name, Institution, Domain & Word-Boundary Exclude Guards (v3.0)**:
   - `author_matches()` requires exact given-name equality (or joined hyphen-normalized equality such as `Long-Qing` vs `Longqing`) whenever both sides have `len > 1`, preventing cross-given-name collisions like `Chao Li` vs `Can Li`; single-letter initial matching applies only when at least one side is a 1-letter initial.
   - Require matching affiliation keywords (including institutional moves, e.g., `notre dame,rochester institute` or `namlab,dresden`). When OpenAlex has missing affiliation metadata on brand-new 2025–2026 articles, `--domain-keywords` fallback is strictly opt-in (empty evaluates `False`, never `True`) so missing-affiliation homonyms cannot leak through.
   - `--exclude-keywords` matches whole word boundaries (`\b...\b` for ASCII keywords) so terms like `gene` or `crop` never accidentally drop `heterogeneous`, `next-generation`, or `microprocessor`.
3. **Log Exclusions Transparently & Capture Conference Proceedings (v3.0)**: `VALID_TYPES` includes `conference-paper` alongside `proceedings-article`, `article`, `review`, `letter`, and `editorial`, ensuring peer-reviewed IEEE/ACM IEDM/VLSI/IRPS/ISCAS/DAC/DATE works are harvested automatically. Save every excluded count in `sources/openalex_crossref_receipt.json` and summarize cleanly in `sources/faculty_profile_notes.md`.
4. **Automatic Preprint, Dataset & Institutional Repo-Mirror Filtering (v2.0–v3.0)**: By default, `fetch_group_works.py discover` strips preprints and data deposits from `clean_works` (`type == "preprint"` / `"dataset"`, DOI prefixes `10.48550/` arXiv, `10.5281/zenodo`, `10.2139/ssrn`, `10.21203/rs.`, `10.26434/chemrxiv`, `10.1101/`, and venue substrings `arxiv`, `ssrn`, `zenodo`, `research square`, `preprint`) plus institutional repository DOI mirrors (`10.17863/cam.`, `10.34734/fzj-`, `10.18154/rwth-`, `10.14279/`) and logs `excluded_preprints_and_datasets_count` and `excluded_repo_mirrors_count` separately in `summary` so peer-reviewed counts and institution/team percentages stay exact. Pass `--include-preprints` only when preprints must be retained explicitly.
5. **Focus-Keyword Slicing for High-Volume PIs (`--focus-keywords`, v2.0)**: When profiling prolific senior PIs who publish across broad areas, pass comma-separated topic substrings via `--focus-keywords` so `discover` outputs `focus_works_count`, `top_focus_cited`, and `recent_focus_2024_2026` (2026 papers first by year+citations, then 2024–2025 papers by citations) in stdout and `summary`.
6. **Accurate Multi-PI Overlap Reporting (v3.0)**: `discover` detects multi-PI groups by distinct target PIs (unique surnames, distinct non-matching full given names, distinct ORCIDs, or explicit `--multi-pi` flag) — never falsely triggered by spelling variants of a single PI (`Xinran Wang, X. Wang, X. R. Wang`). When multi-PI is active, it reports `multi_pi_coauthored_count` (works matching `>= 2` distinct target Author IDs or distinct target surnames) in both `summary` and stdout.

## 2. Polite Crossref/OpenAlex Batching & Concurrent Retry Backoff (Preventing HTTP 429)

- Never hammer `api.crossref.org/works/<doi>` sequentially without pacing.
- Pass `mailto=<contact>` on **all** OpenAlex and Crossref URLs and keep `0.25s` pacing between OpenAlex seed/ORCID requests.
- Batch Crossref DOIs in chunks of 8–10 via `https://api.crossref.org/works?filter=doi:A,doi:B,...&rows=25&mailto=<contact>` with a `0.8s` pause between chunks, falling back to individual requests (`1.1s` pause + retry) only for missed DOIs.
- For concurrent multi-agent runs (v2.0+), `fetch_json` retries up to 4 times on HTTP 429/5xx with polite jittered backoff (`1.5 * (attempt + 1) + 0.2–0.8s` random jitter) so parallel workers do not trip OpenAlex or Crossref rate limits.
- Always clean Crossref HTML tags (`<sub>`, `<sup>`, `<i>`, `<scp>`) and entities (`&amp;`, Unicode non-breaking hyphens `\u2010`) before writing the ledger CSV. `clean_text()` joins `<sub>`/`<sup>` gaps (`MoS <sub>2</sub>` -> `MoS2`) and genuine bare chemical stoichiometry (`HfO 2` -> `HfO2`, `Hf0.5 Zr0.5 O2` -> `Hf0.5Zr0.5O2`) without mangling prose numbers (`of 4.8-V`, `An 8-bit 20.7`, `A 619`, `on 3-D`).
- **Dual ZH/EN Output Layout (v3.1)**: `verify` accepts `--layout auto|zh|en` (default `auto`). When `--out-dir` sits inside `02_课题组/` or already contains `论文台账.csv`, `简报.md`, or `raw/`, it writes `论文台账.csv` + `raw/openalex_crossref_receipt.json`; otherwise it writes `works.csv` + `sources/openalex_crossref_receipt.json`.

## 3. Conservative `pi_role` Assignment

- `corresponding-lead`: Small/independent group paper (`<=4` authors) where target PI is corresponding or last/first author, OR single-institution last corresponding lead (including solo/group reviews).
- `co-corresponding-theory` / `co-corresponding-exp` / `co-corresponding-review`: Confirmed multi-institution corresponding author (via OpenAlex `is_corresponding` or publisher HTML correspondence block). For `work_type == "review-perspective"` / `"review"`, multi-institution corresponding authors default to `co-corresponding-review` (never mislabeled `co-corresponding-theory`).
- `coauthor`: Default conservative label whenever correspondence is unverified or target PI is a middle/collaborating author. Never fabricate corresponding status.

## 4. Local Zotero Reconciliation & Privacy

- When reconciling a local Zotero collection, inspect all subcollections recursively, paginate past 50 items, and explicitly separate primary group papers from homonyms, errata, cover art, duplicates, and external reference papers.
- Never copy paywalled full-text PDFs or copyrighted figures into `sources/`.
- Never write absolute local Zotero storage/profile filesystem paths (`C:\Users\...\Zotero\storage\...`) into any output file; store Zotero item keys and collection keys only.
