# Communication Technique: 5-Stage Iterative Workback → Traceability → Materiality Loop

> **Shorthand cue:** `"Workback + 100% Trace + Materiality"`
> **Core idea:** AI techniques are ultimately **communication techniques** — structuring shared clarity between human reviewer and model.

Use this loop for high-stakes briefs, multi-source comparisons, quotes, contracts, architecture specs, constraint puzzles, and open-ended research discovery. Skip it for simple 1-step lookups.

## Stage 0 — Collate Verbatim Inputs (Zero Interpretation)
- **Atomic Question Split (`Q1`, `Q2a`, `Q2b`…):** Break compound questions into atomic sub-questions so every part gets its own verifiable output row.
- **Side-by-Side Verbatim Back-Propagation Table (`ID | Verbatim Words | Plain-English Fact & Flag`):** Extract every requirement (`R1..Rn`) and source clause (`A1..An`, `B1..Bn`, …) side-by-side against untouched source text. Check every word back to catch marketing fluff, unstated currency, product-name drift, unstated effective status, and wording ambiguities.

## Stage 1 — Work Backward (Goal & Proof Design)
- Define the exact target outcome and tables first, then trace backward to the exact evidence, math, or decisions required.
- **Branch-Level Materiality Gate (for Nested / Shared Sub-Workbacks):** Before spawning any sub-workback plan for a missing answer, run the **4-Test Materiality Assessment** below. Spawn only if **material**; otherwise park with confidence and a revisit trigger.

## Stage 2 — Execute Forward (Prove & Tag Confidence)
Pull strictly from Stage 0, run deterministic checks (Python/solver emitting citation-linked JSON), and tag every input/finding honestly:
- **`Confirmed`** — exact verbatim source available.
- **`Range / Estimate`** — tag confidence (`Low` / `Medium` / `High`) and assumptions.
- **`Unknown — Needs Research`** — missing fact; triggers follow-up loop if material.
- **`Blocked — Alternate Approach`** — dead end or violated hard rule; triggers pivoting Stage 1.

## Stage 3 — Coverage Audit & Iterate
- Account for **100% of Stage 0 IDs** (`Answered` / `Used` / `Superseded` / `Contradicted` / `Ambiguous` / `Open Gap`).
- Loop back to Stage 1 whenever missing data, low-confidence ranges, or blocked paths require another pass.

## Stage 4 — Materiality Triage & Actions
Split all unknowns and assumptions into 3 buckets so the reader sees only the actions that matter:
1. **`Material Now`** — changes the decision immediately; list concrete next actions.
2. **`Conditional`** — matters *only* if a candidate survives Gate 1; hold until then.
3. **`Immaterial`** — zero impact right now; park with **Confidence + Revisit Trigger**.

**Closed-Brief vs. Real-World Rule:** In a closed brief/exam, stated failures are hard stops (note wording assumptions). In a real-world decision, check whether a workaround, terminology gap, or newer policy could flip a `FAIL` to a `PASS` — *only* if the option is worth rescuing.

## 4-Test Materiality Assessment (When Hard Numbers Don't Exist)
If **any one** test says yes, treat the item as **Material**:
1. **Decision-Flip:** Would a surprising real answer change which option is picked?
2. **Rough Band:** Is the likely swing tiny, medium, or huge?
3. **Blast Radius / Irreversibility:** If wrong, is it a quick undo or a locked-in mistake / lost data?
4. **Shared Dependency:** Does this unknown block **multiple** goals or sub-plans at once?
