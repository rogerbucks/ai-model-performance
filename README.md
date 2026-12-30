# AI Model Performance Lab

Public benchmark suite, human-steering playbooks, and blind evaluation lab asking one practical question:

> **Can structured human input and distilled playbooks push an AI model — including smaller or local open-weight models — past its solo base-settings ceiling?**

## Key Findings So Far

### Pilot Run 1 (`benchmarks/core/` — C1, C3, C4)

| Problem | Lever Tested | Small Model Solo | Small Model + Lever | Delta (`pts/min`) | Frontier Solo | Human Blind Rank |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **`C1`** *(Scheduling CSP)* | Prose Fork-Point | `8/12` | `8/12` | `0` (`0.0/min`) | `12/12` | Frontier > Steered > Solo |
| **`C3`** *(Python Bug Hunt)* | Isolated Critic (`v0.2`) | `5/12` | `8/12` | **`+3`** (`+3.0/min`) | `12/12` | Frontier > Critic > Solo |
| **`C4`** *(Vendor Terms)* | Isolated Critic (`v0.2`) | `7/12` | `10/12` | **`+3`** (`+3.0/min`) | `12/12` | Frontier > Critic > Solo |

### Held-Out Transfer Test (Unpublished Set — Aggregate Only)

Playbook `v0.3` rules distilled from `C1/C3/C4` delivered **3-for-3 positive transfer** on 3 unseen held-out problems (`+1`, `+4`, `+2` — avg **`+2.3` pts** on a `0–12` blind rubric), and on an over-building reframing task the small model + Playbook `v0.3` beat the frontier solo model in blind human ranking.

> **Held-out firewall:** Transfer-test prompts are kept strictly outside this public repo so future model training crawlers cannot memorize them.

## Repo Layout

- `playbooks/playbook-v0.4.md` — 9-rule **Human Steering Playbook `v0.4`**
- `patterns/workback-trace-materiality.md` — **5-Stage Iterative Workback → Traceability → Materiality Loop**
- `benchmarks/core/` — `problems.json`, `answer_keys.json`, and `rubric.json` (`0–12` blind rubric)
- `results/pilot_run_1.jsonl` — sanitized Pilot Run 1 scores in open JSONL format
- `scripts/check_public_safe.py` — CI leak guard (blocks private paths, secrets, and held-out leaks)
- `scripts/verify_suite.py` — deterministic Python verification for `C1`, `C3`, `C4`, and `results/*.jsonl`
- `scripts/run_benchmark.py` — zero-dependency runner for any OpenAI-compatible API (local or cloud)

## Quickstart

```bash
# Run public-safety & held-out leak guard
python3 scripts/check_public_safe.py

# Deterministically verify C1, C3, C4 ground truth and JSONL results schema
python3 scripts/verify_suite.py

# Preview requests without calling any API
python3 scripts/run_benchmark.py --dry-run

# Run against any local OpenAI-compatible server (e.g., oMLX, vLLM, llama.cpp, Ollama)
python3 scripts/run_benchmark.py --base-url http://127.0.0.1:8000/v1 --model <model-id> --mode v0.4
```

Outputs and shuffled blind review packets are written to `runs/` (gitignored).

## License

MIT — see [LICENSE](LICENSE).
