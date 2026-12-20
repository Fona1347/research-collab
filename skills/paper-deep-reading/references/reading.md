# Focused evidence handoff

Use a compact record only when another reader needs to trace the evidence, the user requests a saved record or a survey will consume it. A normal chat answer needs no files. Use the topic owner's output convention.

## What to inspect

Skim can screen an abstract, a short excerpt or selected body sections. Deep requires the original body, the actual methods and results needed to evaluate the point, a countercheck, and a limitation. Audit adds the six checks below. Record actual omissions, including missing supplemental data. Inspect a figure if a claim depends on the plotted data. A narrowly scoped audit can conclude unresolved.

| Check | Record |
|---|---|
| identity | Version, study family, corrections or publication status checked |
| measurement | Units, axes, operation, sample, uncertainty, direct vs inferred |
| comparator | Baseline fairness, normalization and selection |
| confound | Rival explanation or missing control, plus impact |
| external | Specific outside evidence, or why external verification was limited |
| reproducibility | Information available to repeat the claim, what is missing and the decisive recheck |

The result is supported, qualified, unresolved or contradicted **within the stated scope**. Use [the report workflow](full-reading.md) for canonical records and the report-specific gate checks. Do not substitute a compact packet for a deliverable the user requested.

## Exchange

From the skill root, verify a list or write a new packet. No API keys, registry or other skill imports are needed.

~~~text
python -B scripts/reading_packet.py TOPIC notes.json
python -B scripts/reading_packet.py TOPIC notes.json --output raw/readings-v1.json
~~~

The output parent must exist. The writer refuses to replace an existing record. Use a new filename for a revision. It signs no data and performs no semantic verification. Its digest detects accidental changes. The host must compare locators and observations with the original, including any revisions.

Each input is one JSON array. A minimal **synthetic** screen looks like this.

~~~json
[{"id":"R1","title":"Example source","source_url":"https://example.org/paper","depth":"skim","scope":"abstract","takeaway":"Candidate method only","limitation":"Protocol not assessed","findings":[{"basis":"abstract","locator":"Abstract, last sentence","observation":"A comparison was proposed."}]}]
~~~

- Use stable R1, R2, ... identifiers and the exact registered title. Include the DOI in bare form if known. For DOI-less sources include the registered public source_url when sharing with a survey. Never put restricted URLs or paths in free text.
- Supply either a topic-relative UTF-8 body plus identity_check or a catalog label (the caller's raw/literature/LABEL/catalog.json in literature-materials/1 format). The catalog binds the source ID, title, DOI, service, SHA-256 of normalized text and line count. Check the source material itself before writing. The receiving survey reopens this material.
- Scope is abstract, excerpt, sections or complete. The last two require one-based inclusive ranges of lines actually read, sorted and non-overlapping, for example [[14,36],[84,96]]. Count blank lines too. Only use complete if the whole body was actually read in this version. Supplying its length proves nothing about reading. A full text used for a few results is sections.
- Each finding needs a distinct locator, an observation and a basis. For text, table, equation or figure include lines [first,last] within a read range. Use abstract or excerpt when that is the whole basis. Supply a topic-relative PNG/JPEG image and visual_check for each visual observation. Describe what was visible, including any mismatch. A finding based on figure discussion in prose uses text and cites the relevant prose explicitly.
- For deep and audit add methods and countercheck. For audit also supply controls with all six fields in the table and judgment. The envelope contains no document body or image, only the necessary summaries, digests and reading scope. Keep it private until reviewed.
- For a formal run, first check the original directory with check_canonical.py. Keep its claim, source and evidence IDs, conditions and qualification intact. Do not turn a derived brief or the compact record into another independent study.
