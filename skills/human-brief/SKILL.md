---
name: human-brief
description: >-
  Distill multi-step research, audits, comparisons, or side-chat findings into
  a concise human-review-first briefing that retains only key boundaries,
  verdicts, and actionable choices, ending with a single quotable Markdown
  blockquote brief. Use when the user asks for an
  executive brief, research takeaway, decision memo, option comparison, or
  side-chat synthesis ("给我简报", "一句话总结", "汇总核心结论", "调研简报",
  "帮我看看结论"). Skip for trivial 1-2 line Q&A or simple direct edits.
---

# Human-First Executive Brief (`human-brief`)

Deliver only what a human needs to **read, verify, or decide**—keep raw search traces, repetitive tool logs, and low-level process noise out of the answer.

## Output Structure

1. **Direct Verdict First (结论先行)**
   - Start with 1 short sentence stating the overall outcome or answer.

2. **2–3 Scannable Core Sections (只留人类必看项)**
   - Organize strictly around what affects human judgment:
     - **Boundary / Risk / Caveat**：what cannot be overclaimed, where compatibility or assumptions break, or what remains unverified.
     - **Core Evidence / Landscape Verdict**：key factual comparison, real gap, or differentiation against existing alternatives.
     - **Actionable Choices**：at most 2–3 concrete options with concise trade-offs and the recommended choice marked clearly.
   - Keep bullets tight (1–2 lines each) with a **bold anchor phrase** at the start of every bullet.

3. **Closing Quotable Blockquote Brief (文末引用块一句话简报)**
   - End with a `---` divider, a `### 一句话简报` heading, and **one single-sentence Markdown blockquote**:
     ```markdown
     ---

     ### 一句话简报

     > **调研结论**：[一句话同时讲清边界/前提 + 核心判断 + 推荐动作，方便 3 秒扫读或直接 `@Quote` 转发。]
     ```
   - Adapt the bold label naturally to the task (`调研结论` / `选型建议` / `审计结论` / `排查结论` / `一句话简报`).

## Scenario Presets

| Scenario | Core Sections to Keep | Blockquote Label |
| :--- | :--- | :--- |
| **Web / Literature Research** | Host/scope boundary -> Existing landscape/gap -> Positioning or naming advice | `调研结论` |
| **Technical / Tool Comparison** | Hard constraints -> Key trade-off delta -> Recommended pick | `选型建议` |
| **Code / Document Audit** | Blocking defects or risks -> Verification status -> Minimal fix path | `审计结论` |
| **Side-Chat Triage** | Direct answer -> Watch-out caveat -> Next action for main thread | `一句话简报` |

## Guardrails

- **No noise dumping**：Never paste raw search queries, full command logs, or step-by-step narration into the briefing.
- **No false certainty**：Preserve real boundaries, caveats, and unverified gaps inside both the body and the closing blockquote.
- **No forced bloat**：Do not apply this template to trivial 1–2 line Q&A, greetings, or straightforward single-file edits.
