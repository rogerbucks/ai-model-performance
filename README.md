# AI Model Performance Lab

Public benchmark suite, human-steering playbooks, and blind evaluation lab asking one practical question:

> **Can structured human input and distilled playbooks push an AI model — including smaller or local open-weight models — past its solo base-settings ceiling?**

## Key Findings So Far

### Pilot Run 1 — Cloud (`benchmarks/core/` — C1, C3, C4)

| Problem | Lever Tested | Small Model Solo | Small Model + Lever | Delta (`pts/min`) | Frontier Solo | Human Blind Rank |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **`C1`** *(Scheduling CSP)* | Prose Fork-Point | `8/12` | `8/12` | `0` (`0.0/min`) | `12/12` | Frontier > Steered > Solo |
| **`C3`** *(Python Bug Hunt)* | Isolated Critic (`v0.2`) | `5/12` | `8/12` | **`+3`** (`+3.0/min`) | `12/12` | Frontier > Critic > Solo |
| **`C4`** *(Vendor Terms)* | Isolated Critic (`v0.2`) | `7/12` | `10/12` | **`+3`** (`+3.0/min`) | `12/12` | Frontier > Critic > Solo |

### Local Open-Weight Run 1 — `gemma-3-27b-it-4bit` (`benchmarks/core/` — C1, C3, C4)

| Problem | Local Solo | Local + Playbook `v0.4` | Delta | Notes |
| :--- | :---: | :---: | :---: | :--- |
| **`C1`** *(Scheduling CSP)* | `0/12` (28 s) | `0/12` (2,087 s loop) | `0` | Both fell for the Maya-in-Slot-1 trap; `v0.4` looped 184x before runner loop-breaker fix. |
| **`C3`** *(Python Bug Hunt)* | `7/12` (106 s) | `7/12` (134 s extra) | `0` | Same-model critic nitpicked prose instead of deep edge cases; leaked draft notes. |
| **`C4`** *(Vendor Terms)* | `8/12` (39 s) | `8/12` (61 s extra) | `0` | Got `$804/yr` (`$67/mo`) math solo; missed pooled reading, unstated currency, and T&C gaps. |

**Takeaway:** Corroborating Huang et al. (2024), same-model self-critique delivered `+0` lift once the solo draft cleared obvious errors (`C3`/`C4`), and prose constraint solving broke completely (`0/12`), reinforcing **Solver-First (`Lever 4`)** for CSPs and external verifiers/cross-family critics for stronger drafts.

### Held-Out Transfer Test (Unpublished Set — Aggregate Only)

Playbook `v0.3` rules distilled from `C1/C3/C4` delivered **3-for-3 positive transfer** on 3 unseen held-out problems (`+1`, `+4`, `+2` — avg **`+2.3` pts** on a `0–12` blind rubric), and on an over-building reframing task the small model + Playbook `v0.3` beat the frontier solo model in blind human ranking.

> **Held-out firewall:** Transfer-test prompts are kept strictly outside this public repo so future model training crawlers cannot memorize them.

## Repo Layout

- `playbooks/playbook-v0.4.md` — 9-rule **Human Steering Playbook `v0.4`**
- `patterns/workback-trace-materiality.md` — **5-Stage Iterative Workback → Traceability → Materiality Loop**
- `benchmarks/core/` — `problems.json`, `answer_keys.json`, and `rubric.json` (`0–12` blind rubric)
- `results/pilot_run_1.jsonl` — sanitized Pilot Run 1 cloud scores in open JSONL format
- `results/omlx_gemma3_27b_run_1.jsonl` — sanitized local `gemma-3-27b-it-4bit` Run 1 scores in open JSONL format
- `scripts/check_public_safe.py` — CI leak guard (blocks private paths, secrets, and held-out leaks)
- `scripts/verify_suite.py` — deterministic Python verification for `C1`, `C3`, `C4`, runner loop guards, and `results/*.jsonl`
- `scripts/run_benchmark.py` — zero-dependency OpenAI-compatible runner with SSE streaming repetition-loop circuit breaker, `max_tokens` ceiling, and wall-clock timeout

## Quickstart

```bash
# Run public-safety & held-out leak guard
python3 scripts/check_public_safe.py

# Deterministically verify C1, C3, C4 ground truth, loop guards, and JSONL results schema
python3 scripts/verify_suite.py

# Preview requests and safety caps without calling any API
python3 scripts/run_benchmark.py --dry-run

# Run against a local OpenAI-compatible server (e.g., oMLX, vLLM, llama.cpp, Ollama)
python3 scripts/run_benchmark.py \
  --base-url http://127.0.0.1:8080/v1 \
  --model <model-id> \
  --mode both \
  --max-tokens 2048 \
  --max-seconds 180
```

Optional sampling controls for loop-prone quantized models: `--frequency-penalty 0.2 --presence-penalty 0.1` (use `--no-stream` to disable SSE streaming if a server does not support it; streaming repetition-loop detection is ON by default with `--loop-repeats 3`).

Outputs and shuffled blind review packets are written to `runs/` (gitignored).

## License

MIT — see [LICENSE](LICENSE).
