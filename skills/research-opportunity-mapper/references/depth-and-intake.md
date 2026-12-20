# Choosing depth and bringing prior work into Mapper

Keep the task, discovery lens and domain lens independent of the work budget.
Start here after the invocation boundary. The user's constraints take priority.
This file describes intake and scope. The formal [schema](schemas.md) and
[mode gates](run-modes.md) still apply to every persisted run.

## Contents

- [Quick](#quick)
- [Standard and Deep](#standard-and-deep)
- [Evidence from a survey](#evidence-from-a-survey)
- [Workspace fit](#workspace-fit)

## Quick

Answer in the user's language in about one page. No directory or manifest by
default. Skip the formal configuration prompt. State the provisional lenses and
the question, then give a concrete explore, hold or stop judgment. Name the
hardest conventional alternative, nearest work under other terminology, and
the strongest reason the judgment could be wrong. Describe actual search
coverage and cite what you inspected. A no-search answer is a hypothesis
screen. Never claim novelty, exhaustive coverage or validated feasibility.

Offer zero to three genuinely distinct possibilities. For each, identify the
state variable, competing explanation, matched baseline, cheapest discriminating
pilot in roughly two weeks and what result would kill the idea. Make unknown
access explicit. Give the next check even when no opportunity survives. Avoid
inventing risk buckets or a portfolio. Honor requests for a still shorter answer.

When the user wants a reusable brief, save one JSON object outside the Skill.
Below is a no-candidate fixture. Validate with
`python -B -X utf8 scripts/research_intake.py quick BRIEF --workspace-root ROOT`
or use `-` on stdin. All intake commands are read-only. A new formal analysis
can record it with `--quick-brief BRIEF`.

~~~json
{
  "schema": "mapper-scout/1", "as_of": "2025-05-10",
  "question": "Does the measured state justify a pilot?",
  "decision": "hold", "reason": "The bandwidth-matched control is missing.",
  "scope": "Hypothesis screen only. No papers inspected.",
  "assumptions": ["A control device can be made."],
  "unknowns": ["Noise after bandwidth matching"],
  "next": "Measure the control using the same sampling chain.",
  "sources": [], "routes": []
}
~~~

Source rows require `id` (R1, R2, ...), `title`, stable `url`, `locator` and
`access` (abstract, page, full). Route rows require `mechanism`, `alternative`,
`baseline`, `pilot`, `kill`, and `evidence` (an array of R IDs). Explore needs
at least one inspected source per proposed route. A legacy Quick 1.2 manifest
can be checked with `research_intake.py legacy-quick FILE` and registered using
`--legacy-quick FILE`. The old validator remains with the explicit alias. Keep
old files untouched. Never relabel their identity, use them as a formal parent
or pass them to upgrade_run.py.

## Standard and Deep

Use Standard for an ordinary formal decision. Confirm inferred axes once.
Set `init_run.py --depth standard` (default). Apply the selected mode's whole
contract including coverage, decision-critical checks, a staged validation plan
where relevant, and the reader report. Respect chat-only or plan-only requests.
Describe any uncompleted gates instead of declaring a formal run complete.

Use `--depth deep` for a major commitment. Work through the strongest rivals,
expand to functionally equivalent neighboring fields, run a separate challenge
pass, then test the result under a changed cost, access or performance assumption.
In an audit restricted to existing artifacts, do these checks within that corpus
and state what could not be checked. In the reader report explain which finding
or assumption could reverse the judgment. In run-manifest.json complete every
field of `depth_review` before marking complete. Refer to specific working IDs.

| Field | What to record |
|---|---|
| primary_checks | Decisive original passages, conditions, chain independence, exclusions and remaining limits |
| counter_search | The strongest competing route or negative result, alternate vocabulary, checked sources and what changed |
| decision_sensitivity | What fails or wins under a changed assumption, and the discriminating test |
| review_method | Actual reviewer or distinct self-review pass, challenges and revisions made |

Use a separate reviewer only when authorized. Name unavailable checks honestly.
The validator checks structure. A filled field alone cannot establish truth.

## Evidence from a survey

Use a pinned `survey-evidence/1` JSON export inside the authorized workspace.
Inspect it with `research_intake.py survey FILE --workspace-root ROOT --as-of YYYY-MM-DD`.
Pass the same file via `init_run.py --survey-evidence FILE`. The file digest
protects the CTX reference. The envelope digest identifies the data revision.
Neither authenticates a publisher. Keep the revision, limits and unsearched lanes.
Never import the report as an original or treat a handoff as a canonical reading.

Each queue row proposes one claim and evidence pairing. For each decision-critical
row open the original and match the locator, experimental conditions, unit, study
type, independence, competing evidence and publication status. Record rejected
rows and reasons in the search log. Map the accepted claim to a fresh B/M/S/CL
ID under the selected mode's contract. Assign the evidence a fresh E ID.
Keep the origin (digest/C/E/R), title, DOI or URL, access, chain, stance and exact
locator in the evidence matrix or its trace note. Reassess confidence. Use a
separate canonical reading only if actually available. No ID or verdict is
automatically inherited. For run-audit use the audit artifacts.

## Workspace fit

For personalized ranking use a user-designated background file through
`--capability-profile FILE`. For group equipment use the explicit cumulative
`--capability-root PATH/TO/vN`. Preview with
`research_intake.py capabilities PATH/TO/vN --workspace-root ROOT`.
The adapter verifies each version from v1 to vN against its profile-manifest.json
and hashes only the declared capability tables, reuse interfaces, addenda and
README. It never scans underlying sources. Report any mismatch. An explicitly
selected earlier verified version is a limited fallback. Preserve disputed data.

Separate background, listed equipment, demonstrated local work, present access
and user-approved decisions. Keep time, cost and collaboration constraints current.
Check the workspace's index for designated profiles only when authorized. Prefer
a verified version over an old bundled snapshot. Treat missing capability as
unknown. Keep private context local, outside search queries and public packages.
