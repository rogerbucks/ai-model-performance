# Agent Guidelines

- **This repository is public.** Never commit secrets, personal details, emails (other than GitHub noreply / `example.com`), local filesystem paths, machine hostnames, or private notes.
- **Held-out firewall:** Never commit held-out transfer-test prompts (`H1–H3` or future transfer sets) to this repo. Keep them strictly local so transfer measurements stay uncontaminated.
- **Commit identity:** Commit using a GitHub noreply address and sign off commits (`git commit -s`). Use merge commits only — never squash or rebase `main`.
- **Checks before push:** Run:
  - `python3 -m py_compile scripts/check_public_safe.py scripts/verify_suite.py scripts/run_benchmark.py`
  - `python3 scripts/check_public_safe.py`
  - `python3 scripts/verify_suite.py`
  - `python3 scripts/run_benchmark.py --dry-run`
- **Pull requests:** Push feature branches and open PRs linking the relevant issue (`Closes #N` or `Part of #N`). Never push directly to `main` or bypass failing checks.
