# Changelog

## Unreleased

## v2.2.0 - 2026-12-23

- Mapper 2.3.0 offers Quick, Standard and Deep from the same entry point. It can
  import a prior survey for verification and assess local fit separately from
  the strength of the evidence.
- **Quick 2.0.0 changes the default output.** Explicit use of the old Skill name
  now returns a short assessment in chat. To reproduce the original artifacts,
  request legacy Quick 1.2 reproduction in a fresh directory. Existing Quick 1.2
  runs remain readable.
- Paper Deep Reading 1.1.0 supports skim, deep and audit modes. Its handoff
  distinguishes selected passages, full reading and visual checks. Formal
  reports retain the six original checks.
- Research Lookup 0.3.1 documents screening and study linkage. Sci-Plot 0.3.3
  distinguishes independent experimental units from repeated measurements.
  Core checks remain available without optional methodology Skills.
- The collection and all 13 bundled Skills adopt MITNC-1.0. Previous releases
  retain their original terms. See the [release notes](docs/releases/v2.2.0.md).

## v2.1.0 - 2026-12-14

- Publish [13 independently versioned Skills](docs/compatibility.md) with a generated [version index](versions.json), component histories and offline consistency checks. See the [release notes](docs/releases/v2.1.0.md).

- Sci-Plot 0.3.2 keeps solver-specific field mappings in project scripts. Use `load_npz_field` with explicit keys, units and frame selection. The optional EasyPlot check remains available.

- Add `human-brief` for evidence-based decision briefs and `pi-card` for bilingual research group dossiers, including offline regression tests for the latter.

- Add unified `--id-prefix` (`--fn-prefix` alias) and `--preset chat-gfm` to `md-citation` for shared-DOM multi-turn chat isolation across Schemes A–D (`[^c<ts><rand>-1]` and `#ref-<prefix>1` while rendering visually as `1, 2, 3...`), with lossless prefix stripping back to bare `[^1]`/`#ref-1` on `convert`, uniform-prefix enforcement and prefixed hygiene checks in `verify`, and updated file-vs-chat guidance and regression tests.
- Rename `typora-citation` to `md-citation` to reflect host-neutral Markdown citation support across GFM-footnote environments (Google Antigravity, Typora, Obsidian, GitHub/GitLab) and fallback Schemes B–F, updating presets (`md-*`), workspace config discovery (`.md-citation.json` with `.typora-citation.json` fallback), and documentation.
- Add `md-citation` (V2.0, originally `typora-citation`) for academic Markdown citation formatting, multi-scheme conversion (`A`–`F`, defaulting to GFM jump-and-return footnotes `[^1]` with B–F fallbacks), and deterministic QA verification: adds 7 bibliography styles (`ieee` built-in default, `gbt7714`, `nature`, `apa`, `vancouver`, `acs`, `chicago`) with user-configurable persistent defaults (`config` subcommand writing skill `config/local.json` or workspace `.md-citation.json`), verified clickable trailing source hyperlinks (`[DOI](...)`, `[arXiv](...)`, `[Website](...)`, or custom `--link-label`), lossless cross-style round-trip conversion, trailing-link/DOI-mismatch QA checks, and offline synthetic regression coverage (`--component citation`).
- Update Insight (见微) to V2.5 with an on-demand native-level English academic prose layer (`references/english-prose.md`, loaded only when deliverables include English; zero token overhead on Chinese tasks): adds explicit edit-depth tiers (`Copyedit / Line edit / Compose`), Given–New information flow, nominalization/voice/tense rules, a 7-tier evidence-status-to-English-verb mapping with Chinese-to-English drift guards (`significantly`, `verify`, `for the first time`), 3-question functional AI-pattern and English meta-label checks, Chinglish/translationese repair, a 6-field venue register matrix (Nature/Science, IEEE, Clinical CONSORT/STROBE, Economics/Quantitative SS, Pure Mathematics, Humanities/Law) with English internal audit note headers, and English writer handoff/post-draft checks in `references/protocol.md`; also updates `skills/insight/README.md` with refreshed scenario GIFs and one-shot setup prompt.
### Already present in the v2.0.0 tag

The tag contains ten Skills, including Insight. The original nine-Skill release notes below describe the earlier package lineup. These entries were already in that tag's Unreleased section.

- Update Insight (见微) to V2.4 for cross-disciplinary generality and fallback reliability: clarify primary suitability for experimental/computational/quantitative research vs. lightweight/dual-genre use for humanities, law, pure mathematics, and qualitative work; add a 7-paradigm epistemic matrix with explicit non-experimental exemptions (no forced numerical-experiment checks for pure math, no unsolicited prevalence extrapolation or quantitative/intervention future directions for qualitative studies, and doctrinal element subsumption / textual corroboration / steelman engagement for law and humanities); enforce loading `references/argument.md` when nominal polishing hits substantive evidence conflicts; add universal no-memory-fabrication & honesty-floor guardrails, English epistemic-hedging calibration, PRISMA convergence boundaries, compact non-repetitive co-build presentation, native-tool-to-text Q&A & compaction recovery fallbacks, subagent history-inheritance/handoff-purity guards, and writer `argument.md` allowlist (`跨学科范式校准与豁免`, `展开方法`, `意义、必要性与充分性`) plus post-draft claim-strength/genre checks in `references/protocol.md`.
- Update Insight (见微) to V2.3 for portable cross-host use: bundle single-question decision and host-adaptation rules in `references/decision-interaction.md` (removing the external `grill-me` dependency and top-level host-specific `fork_turns` / `$insight` coupling), separate internal-review audit blocks from formal publication draft conventions, add bounded post-drafting verification against approved decisions, and tighten writer/coordinator guardrails.
- Add Insight (见微) V2.2 for literature-grounded argument development, focused editing, and independent review with explicit author approval before drafting.
- Update Sci-Plot to 0.3.0 with shared export and audit delivery for figure specs and custom Matplotlib figures, hash-bound manifests and visual-review records, physical-size/font checks, and explicit rectangular-field adapters with time selection and component interpolation. Keep existing styles and configuration entry points, and add synthetic workflow regression coverage.
- Keep Paper Deep Reading citations as superscript Markdown footnotes across validation scopes. Add reserved main-locator and secondary-citation keys with explicit cited-via provenance, original reference numbers and unverified-source disclosure, without changing external evidence counts or permissions. Default new reports to native footnote return controls without visible HTML anchors, retaining explicit legacy backlink validation. Run citation QA for every full report; detect plain-link substitutes, broken markers, empty link definitions and missing citations, preserve mixed definition sections, and require actual reader-renderer verification separately from syntax checks.
- Rework Paper Deep Reading around developed background, prior work, method rationale and the paper's argument. Give the body room for key equations, coupling and reasoning steps. Restore default blockquote caption overviews, meaningful bold leads and a flexible figure-layout example; distinguish headings, captions and developed analysis, and inspect the rendered report during existing delivery QA. Consolidate prose rules without word or format quotas, preserving canonical evidence, complete panel coverage and citations.
- Complete the reader's information card with first/corresponding authors, visible DOI identifiers, distinct version/publication/reading dates, actual material coverage and useful resource links. Retain operational records outside the reader narrative.
- Clarify reuse of unchanged verified work during an authorized reading continuation, and extend synthetic experimental, theoretical and qualitative writing cases to cover explanatory depth, background, caption/body separation, equation readability and meaningful emphasis. Compare layouts with scientific content held constant. Evidence schemas and validation scripts are unchanged.

## v2.0.0 - 2026-09-23

First Research Collab collection release, following the Paper Collab V1.2.1 lineage.
Includes nine independently versioned Skills; evidence schemas remain unchanged.

- Bind new distributions to explicit per-Skill inventories and require an explicit original restore target with receipt ownership checks; retain legitimate old backups/archive reads.
- Reject stale or unverifiable MinerU input caches; check public HTTP destinations and DNS before connections and every redirect, including robots, and strip cross-origin credentials.
- Apply Sci-Plot panel styles at axes creation, retain fonts at export, and share bar/heatmap data guards between validation and rendering (0.2.1).
- Capture Quick's run date once and add an optional deterministic --date without changing schema 1.2.
- Separate standard reading quality from remote-upload/wider-library authorization, reuse existing grants, and make source-content trust and outgoing-material boundaries explicit across all nine Skills.
- Add read-only Presentation handoff checks and Quick behavior coverage; enable same-repository canonical integration by default and add offline CI with actionable missing-PowerShell diagnostics.
- Document capability/compatibility limits and add bounded synthetic scientific-semantic evaluation cases, separate from structural tests.

- Rewrite the English and Chinese READMEs with a minimal local-reading quickstart and task-specific configuration guidance.
- Use a portable legacy-fixture layout in public Mapper tests while retaining historical hashes and validation assertions; keep original notebook locations private.
- Consolidate nine maintained research Skills under a single editable source tree.
- Add portable packaging, reviewed installation adoption, drift protection and rollback.
- Preserve existing Skill identifiers, evidence schemas and independent version history.
- Keep private research context and external runtimes outside public distributions.
- Preserve the newer Sciverse selection boundary from the active installation.
- Formalized `semantic-footnote-v1` for `paper-deep-reading`: normalized full first-author names, standard journal abbreviations, four-digit years, superscript-only body markers, complete end-of-report definitions, explicit `回到正文` backlinks, Source Registry key fields, and mechanical G5 validation.
- Added a backward-compatible Research Judgment Contract with triggered canonical `N-*` and `D-*` registries for originality, research generativity, perspective shifts, and function-first analysis of design necessity, sufficiency, baselines, counterfactual alternatives, discriminating controls, and matched comparisons.

## V1.2.1 - 2026-07-13

- Changed automatic run names to use the complete first-author name and a journal or publisher abbreviation, with distinct Zotero and non-Zotero separators.
- Added workspace-root `.paper-collab.yaml` output preferences, explicit-path precedence, collision-safe automatic directories, and protection for explicitly named directories.
- Standardized every available main PDF as run-root `<task_name>.pdf`; local and Zotero sources are copied rather than moved, and copied bytes are verified by SHA256.
- Added a narrow copy-only Zotero main-attachment route with formal-publication preference, ambiguity handling, and an absolute prohibition on Zotero writes or source modification.
- Retained `evidence_contract: v1.1`, the V1.0.x presentation fallback, and the existing `paper-presentation` interface.
- Published the runtime Skill payload in a fresh, sanitized repository without local history, research outputs, or machine configuration.
