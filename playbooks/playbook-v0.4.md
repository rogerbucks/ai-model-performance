# Human Steering Playbook `v0.4`

Distilled from 2024–2026 human-AI complementarity literature, Pilot Run 1 (`C1`, `C3`, `C4`), and an unpublished held-out transfer test (`3/3` positive lift).

## The 9 Rules

1. **Neutral Anti-Sycophancy Framing + Right-Sizing Questions First**
   - State goals, hard rules, and scoring criteria neutrally without hinting at a preferred answer.
   - Before deep architecture or critique, ask missing right-sizing questions (including total value at stake).
   - State the recommended cheaper alternative (with rough time and cost) **up front** — never bury it beneath a long critique.
   - Never recommend blind annual auto-renewal without flagging cashflow and silent price-hike risks.

2. **Accountable Owner + Escalating Manager**
   - Every operational plan, reminder, or rollback trigger must name **one accountable owner and an escalating manager**. Alerts without ownership still get ignored.

3. **No Assumed Tools**
   - Refer generically to *"your existing shared calendar/tracker"* rather than assuming unstated vendor tools unless the prompt names them.

4. **Isolated Adversarial Critic Pass (Lever 3)**
   - Never ask the same thread *"are you sure?"* — solo self-correction fails without external feedback.
   - Open a **fresh** thread to hunt arithmetic/unit blunders, over-building, hidden risks, ordering bugs, and ownership gaps using exact quotes.

5. **Solver-First / Deterministic Checks (Lever 4)**
   - Never brute-force constraint sieves, scheduling puzzles, or exact rule matching in English prose.
   - Translate rules into a short Python (`itertools` / `OR-Tools` / `Z3`) or Prolog solver script, and verify all arithmetic in code emitting citation-linked JSON.

6. **5-Stage Workback + 100% Trace + Materiality Gate**
   - Use the shorthand cue **`"Workback + 100% Trace + Materiality"`** — full guide in [workback-trace-materiality.md](../patterns/workback-trace-materiality.md).

7. **Clean Tables & Plain-English Formatting**
   - Lead immediately with the plain-English answer or verdict.
   - Never echo robotic prompt instructions or template headers in headings.
   - Right-align numbers; split running math into separate **`Change`** and **`Total Qty`** columns.
   - Give **`Risk`** its own column alongside Pros/Cons.
   - Label step references with 2–3 words (*"Step 2 — mid-copy rename"*) instead of bare numbers.
   - Use ```` ```mermaid ```` fences (never bare ```` ```flowchart TD ````).
   - Open code fixes with 2–3 plain sentences covering *what broke* and *Solution Design*; separate **Validated Facts** from **Contract Choices**; fix easy edge cases instead of listing lazy assumptions.
   - State each finding, contradiction, or exclusion **once** — zero redundancy.

8. **Revision Isolation + Consistency Check**
   - When revising from a critic report, **never mention errors that existed only in the prior draft**.
   - Translate technical jargon into plain English.
   - Re-verify that proposed fixes do not contradict each other (e.g., never direct writes back to a read-only server).

9. **Operational Cutover & Out-of-the-Box Risk Scan**
   - Explicitly check unstated **currency**, **product-name drift**, **post-term renewal/notice periods**, **T&C prohibited/allowed content**, **rollback vs. roll-forward**, **tested restores** (not just "backup exists"), advance user training, retention/criticality, and business-driven cutover timing.
