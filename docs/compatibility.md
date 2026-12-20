# Compatibility and capability index

This index describes the maintained collection. Pin a release tag or a reviewed Git
commit for a reproducible snapshot; component versions and evidence schemas are independent.
Installing a Skill does not install its dependencies or grant data/service access.

| Skill | Version / changelog | Contract or scope | Needed for the task | Offline coverage |
|---|---|---|---|---|
| paper-deep-reading | [1.0.1](../docs/components/paper-deep-reading/CHANGELOG.md) | Paper Collab V1.2.1 lineage, evidence v1.1, semantic-footnote-v1 | Readable text or an authorized PDF route; discovery/full text for external validation | Canonical integrity, preflight, citations, Mapper API integration |
| paper-presentation | [1.0.0](../docs/components/paper-presentation/CHANGELOG.md) | Paper Collab v1.1 and legacy v1.0.x input | Completed reading package; separate presentation tool for PPTX | Gates, gaps, stale/dangling traces, legacy manual-review routing |
| research-lookup-enhanced | [0.3.1](../docs/components/research-lookup-enhanced/CHANGELOG.md) | Existing evidence records | Provider credentials as documented; pypdf for local PDF; optional parser/HTML libraries | Mock providers, input/cache binding, DNS/redirect/robots boundaries, offline smoke |
| sciverse-research | [0.1.1](../docs/components/sciverse-research/CHANGELOG.md) | Existing evidence-record schema | Authorized Sciverse MCP/API and local token for live work | Routing cases and contract/reference checks |
| research-opportunity-mapper | [2.3.0](../docs/components/research-opportunity-mapper/CHANGELOG.md) | Quick scout v1, formal schema 2.0 | Explicit Mapper decision, optional authorized inputs | Depth gates, four modes, historical pairs, context and evidence intake |
| research-opportunity-mapper-quick | [2.0.0](../docs/components/research-opportunity-mapper-quick/CHANGELOG.md) | Explicit compatibility alias, legacy schema 1.2 | Invoke by name, request legacy reproduction for old output | Dates, no overwrite, incomplete templates and preserved identity |
| sci-plot | [0.3.3](../skills/sci-plot/CHANGELOG.md) | Figure schema 1 | Python 3.11+ and declared plotting dependencies, optional pubfig and local EasyPlot helper | Actual plots/exports, panel styles, precedence, input/output guards |
| zotero-literature-note | [0.3.0-beta](../docs/components/zotero-literature-note/CHANGELOG.md) | Beta | Selected Zotero item/connector; authorized parser as needed | Release payload, references, policy/templates (PowerShell 7) |
| literature-fulltext-acquisition | [0.1.0](../docs/components/literature-fulltext-acquisition/CHANGELOG.md) | Experimental adapter, upstream lock | Windows + PowerShell 7, configured tools and entitlement | Fake-executable guards; configured runtime help only, no live retrieval |
| insight | [2.5.0](../docs/components/insight/CHANGELOG.md) | Writing and review workflow | Primarily targets experimental, computational, and quantitative empirical research; humanities, law, pure math, and qualitative tasks include paradigm exemptions and favor lightweight editing / dual-genre delivery. Loads `references/english-prose.md` on demand for English or Chinese-to-English deliverables (zero overhead for Chinese tasks). Complete independent review requires subagents with fresh histories; decision prompts use bundled `references/decision-interaction.md`. | Package inventory and internal links |
| md-citation | [2.0.0](../docs/components/md-citation/CHANGELOG.md) | Markdown citation workflow | Pure Python 3.10+ stdlib (zero external packages); optional `--online` Crossref REST lookup for missing fields; GFM footnotes (`[^1]`) render jump-and-return in Antigravity/Typora/Obsidian/GitHub/LobeChat with `--id-prefix auto` / `--preset chat-gfm` for shared-DOM chat isolation across Schemes A–D, while Schemes B–F support hosts without GFM footnote rendering; persists user defaults in skill `config/local.json` or project `.md-citation.json` | Multi-style formatting (7 styles), clickable link emission/integrity, persistent config precedence, Schemes A–F round-trip, shared-DOM `--id-prefix` isolation/stripping, anti-hallucination QA |
| human-brief | [1.0.0](../docs/components/human-brief/CHANGELOG.md) | Briefing instructions | Markdown capable client, no runtime dependencies | Package integrity and links |
| pi-card | [3.1.0](../skills/pi-card/CHANGELOG.md) | Bilingual dossier workflow | Python standard library, OpenAlex and Crossref for live verification, optional authorized Zotero access | Synthetic fixtures for identity matching, DOI checks and both directory layouts |

Version links lead to the component histories. The [generated index](../versions.json)
records the authoritative source and content hash for each Skill. The first
independent 1.0.0 baselines do not change input formats or runtime behavior.
An experimental or beta status still applies where indicated.

Python 3.11+ is the collection CLI floor. CI declares Ubuntu/Python 3.11 and
Windows/Python 3.14; inspect the Actions result for a commit before claiming those
environments passed. It uses ordinary `pull_request` events, read-only repository
permission, no research credentials, and pinned official
[checkout](https://github.com/actions/checkout) and
[setup-python](https://github.com/actions/setup-python) actions. Only disposable CI
runners install declared test dependencies; local validation/install never does.

`python scripts/validate.py --component NAME` accepts `collection`, `reading`,
`presentation`, `mapper`, `quick`, `lookup`, `sciverse`, `plot`, `zotero`,
`acquisition`, `citation` or `pi-card`. Default: all. Mapper integration automatically uses the sibling
canonical checker; `ROM_CANONICAL_CHECKER` is an explicit override. Missing
PowerShell 7 blocks a selected PowerShell check with a reason. Unconfigured live
acquisition and absent real history are skips, not successful live checks.

Legacy archive format 1 remains readable by manifest/hashes. Without
`distribution.json` an old archive cannot retroactively prove that each member was
explicitly approved. New source/packages/installations require the inventory.
Legitimate old backups remain usable, but restoration now requires the original
`--skills-root` and verifies paths and receipt ownership before writing.

See [maintenance](maintenance.md), [attribution](sources.md), and
[bounded semantic evaluation](evaluation/README.md). Structural passes do not prove
scientific truth, source independence, permission to transmit material or support
for every host/plugin version.
