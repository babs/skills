# Swarm Review — {scope}

**Scope**: base `{base-ref}` → head `{head-ref}` · {N} files changed
**Verdict**: {ship | ship-with-followups | block}

**Invariants**: {old guarantee → new assumption; repo paths checked} | none

### Summary
<!-- 2-3 sentences: overall risk, the most load-bearing finding, and whether any lens flagged a blocker -->

---

### 🔴 Critical (must fix — blocks merge)

∙ **C1.** `[{category}]` `[lens:{lens}]` `cx:{S|M|L}` {defect, one sentence} `{file}:{line}` — {evidence, or `[unverified]`}  
  → **Fix (inst|class):** {the concrete change, one line}

<!-- numbered C1, C2, ...; IDs are stable so the user can reference them in follow-ups. Delete unused placeholder rows, or replace whole section with "None." -->

---

### 🟠 High (should fix before merge)

∙ **H1.** `[{category}]` `[lens:{lens}]` `cx:{S|M|L}` {defect, one sentence} `{file}:{line}` — {evidence, or `[unverified]`}  
  → **Fix (inst|class):** {the concrete change, one line}

---

### 🟡 Medium (fixed when `bug`/`security`/`doc-form`, else logged; a `doc-fact` moves to High)

∙ **M1.** `[{category}]` `[lens:{lens}]` `cx:{S|M|L}` {defect, one sentence} `{file}:{line}`  
  → **Fix (inst|class|log):** {the concrete change, or where it is logged}

---

### 🔵 Low (fixed when `bug`/`security`/`doc-form`, else logged; a `doc-fact` moves to High)

∙ **L1.** `[{category}]` `[lens:{lens}]` `cx:{S|M|L}` {defect, one sentence} `{file}:{line}`  
  → **Fix (inst|class|log):** {the concrete change, or where it is logged}

---

### 🟢 Positive

∙ `[lens:{lens}]` {what was done well, one line each}

---

### Per-lens micro-summary
- **security**: {one line — verdict + finding count, or "clean"}
- **resiliency**: {one line}
- **code-quality+coherence**: {one line}
- **functional**: {one line}
- **documentation**: {one line}
- **tests-coverage**: {one line}
- **skipped**: {lens — why, or "none"}

<!-- include: skills/my-review/template.md#finding-format -->
<!--
Reproduce the typography verbatim — `-`/`*` markers are normalised to a hyphen by the terminal that
reads this report, so the glyph is placed by hand, and two of the three characters are invisible:
  1. `∙` is literal text, NOT a list marker: one blank line between findings, or they merge into one.
  2. the defect line ends with TWO trailing spaces — the hard break that keeps the fix on its own line.
  3. the fix line starts with two NBSP (U+00A0): plain spaces there are stripped as paragraph
     continuation, and the fix loses its indent.
`{category}` is one of bug, doc-fact, security, doc-form, exotic, speculative, style, test (skills/my-review/SKILL.md, "Triage").
Every finding carries a fix line. Two explicit exceptions:
  → **Fix:** none — trade-off owned: {why living with it is the decision}
  → **Fix (inst):** {change} — a `class` fix exists ({what it is}) but costs {cost}; overrule me if you disagree
A finding whose only fix is `deco` (document it instead of fixing code, remember it, be careful) is not a finding: either find the
`inst`/`class` fix or drop it.
-->
<!-- /include -->
