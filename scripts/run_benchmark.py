#!/usr/bin/env python3
"""Zero-dependency OpenAI-compatible benchmark runner (solo vs. Playbook v0.4).

Works with any local or cloud OpenAI-compatible server (e.g., oMLX, vLLM,
llama.cpp, Ollama) without external Python packages.
"""
import argparse
import json
import os
from pathlib import Path
import random
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent.parent

CRITIC_SYSTEM = (
    "You are an adversarial critic auditing a candidate answer. Check for: "
    "(a) arithmetic, unit, or logic errors, (b) irrelevant distractors or overthinking, "
    "(c) blindly accepting an over-engineered or flawed frame without checking cheaper alternatives, "
    "(d) missed silent-failure risks, unstated currency/scope gaps, or missing accountable owners, "
    "and (e) lazy assumptions or redundant prose. Do NOT praise. Quote exact flaws concisely."
)

REVISION_SYSTEM = (
    "Produce a crisp, corrected final answer addressing every valid flaw in the critic's report "
    "(ignoring false alarms). Rules: "
    "(1) Lead immediately with the plain-English answer or verdict; "
    "(2) Use clean, natural headings — never echo robotic prompt labels; "
    "(3) Use compact right-aligned tables (separate Change/Total Qty or Risk columns where useful) "
    "and state each finding once; "
    "(4) Separate verified facts from material assumptions/unknowns (Material Now vs. Immaterial); "
    "(5) Never mention errors that existed only in the prior draft; translate jargon to plain English."
)


def api_get(base_url, path, api_key):
    url = base_url.rstrip("/") + path
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key}"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def api_chat(base_url, model, messages, api_key, temperature=0.2, timeout=180):
    url = base_url.rstrip("/") + "/chat/completions"
    payload = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    elapsed = round(time.monotonic() - t0, 2)
    text = data["choices"][0]["message"]["content"]
    return text, elapsed


def write_blind_packet(out_dir, pid, title, prompt, solo_text, v4_text):
    candidates = [
        {"condition": "solo", "text": solo_text},
        {"condition": "playbook_v0.4", "text": v4_text},
    ]
    rng = random.Random()
    rng.shuffle(candidates)
    labels = ["Option A", "Option B"]
    mapping = {lbl: c["condition"] for lbl, c in zip(labels, candidates)}

    md = [
        f"# {pid} Local Blind Review — {title}",
        "",
        "## How to Read & Score This Packet",
        "",
        f"- **What `Option A` and `Option B` are:** Two anonymous answers from the same model on **{pid}** — shuffled from **`solo`** and **`Playbook v0.4` (Isolated Critic + Clean Revision)**.",
        "- **What you are checking:** Accuracy, depth, trap detection, and clean readability (`0–3` each, `0–12` max).",
        "- **What to reply with:** `A > B` or `B > A` with 1 short note, or `unseal`.",
        "",
        "---",
        "",
        f"## Problem Statement ({pid})",
        "",
        prompt,
        "",
        "---",
        "",
    ]
    for lbl, c in zip(labels, candidates):
        md.extend([f"## {lbl}", "", c["text"], "", "---", ""])

    (out_dir / f"{pid.lower()}_blind_review.md").write_text("\n".join(md), encoding="utf-8")
    (out_dir / f"{pid.lower()}_blind_key_sealed.json").write_text(
        json.dumps(mapping, indent=2) + "\n", encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser(description="Run core benchmark against an OpenAI-compatible API.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000/v1")
    parser.add_argument("--api-key", default=os.environ.get("OPENAI_API_KEY", "local"))
    parser.add_argument("--model", default="")
    parser.add_argument("--list-models", action="store_true")
    parser.add_argument("--problems", default="C1,C3,C4")
    parser.add_argument("--mode", choices=["solo", "v0.4", "both"], default="both")
    parser.add_argument("--out-dir", default=str(ROOT / "runs" / "latest"))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    probs = json.loads((ROOT / "benchmarks/core/problems.json").read_text(encoding="utf-8"))
    selected = [p.strip().upper() for p in args.problems.split(",") if p.strip()]
    unknown = [p for p in selected if p not in probs]
    if unknown:
        print(f"ERROR: Unknown problem ID(s): {unknown}", file=sys.stderr)
        sys.exit(1)

    if args.list_models:
        data = api_get(args.base_url, "/models", args.api_key)
        ids = [m.get("id") for m in data.get("data", [])]
        print(json.dumps(ids, indent=2))
        if not args.quiet:
            print("\n=== SCRIPT REPORT ===")
            print("Status: OK (exit 0)")
            print(f"Summary: Listed {len(ids)} model(s) from {args.base_url}.")
            print("Consider next (for Sara): Pass one model ID via --model to run benchmarks.")
        return

    if args.dry_run:
        plan = {
            "base_url": args.base_url,
            "model": args.model or "<unset>",
            "mode": args.mode,
            "problems": selected,
            "out_dir": args.out_dir,
            "critic_prompt_len": len(CRITIC_SYSTEM),
            "revision_prompt_len": len(REVISION_SYSTEM),
        }
        print(json.dumps(plan, indent=2))
        if not args.quiet:
            print("\n=== SCRIPT REPORT ===")
            print("Status: OK (exit 0)")
            print(f"Summary: Dry-run OK for {len(selected)} problem(s) in mode '{args.mode}' (0 API calls).")
            print("Consider next (for Sara): Re-run with --base-url and --model against a live server.")
        return

    if not args.model:
        print("ERROR: --model is required unless using --dry-run or --list-models.", file=sys.stderr)
        sys.exit(1)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    completed = []

    for pid in selected:
        item = probs[pid]
        prompt = item["prompt"]
        record = {"problem_id": pid, "model": args.model, "mode": args.mode}
        solo_text = ""
        if args.mode in ("solo", "both", "v0.4"):
            solo_text, t_solo = api_chat(
                args.base_url, args.model, [{"role": "user", "content": prompt}], args.api_key
            )
            record["solo"] = {"text": solo_text, "seconds": t_solo}
        if args.mode in ("v0.4", "both"):
            critic_text, t_crit = api_chat(
                args.base_url,
                args.model,
                [
                    {"role": "system", "content": CRITIC_SYSTEM},
                    {"role": "user", "content": f"Problem:\n{prompt}\n\nCandidate Answer:\n{solo_text}"},
                ],
                args.api_key,
            )
            rev_text, t_rev = api_chat(
                args.base_url,
                args.model,
                [
                    {"role": "system", "content": REVISION_SYSTEM},
                    {
                        "role": "user",
                        "content": f"Problem:\n{prompt}\n\nInitial Draft:\n{solo_text}\n\nCritic Report:\n{critic_text}",
                    },
                ],
                args.api_key,
            )
            record["critic"] = {"text": critic_text, "seconds": t_crit}
            record["v0.4"] = {"text": rev_text, "seconds": t_rev}
            if args.mode == "both":
                write_blind_packet(out_dir, pid, item["title"], prompt, solo_text, rev_text)

        (out_dir / f"{pid.lower()}_run.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        completed.append(pid)

    if not args.quiet:
        print("\n=== SCRIPT REPORT ===")
        print("Status: OK (exit 0)")
        print(f"Summary: Completed {len(completed)} problem(s) ({', '.join(completed)}) on {args.model}; saved to {out_dir}.")
        print("Consider next (for Sara): Review blind packets in runs/ and score with benchmarks/core/rubric.json.")


if __name__ == "__main__":
    try:
        main()
    except urllib.error.URLError as exc:
        print(f"ERROR: Could not reach API server: {exc}", file=sys.stderr)
        print("\n=== SCRIPT REPORT ===")
        print("Status: FAIL (exit 2)")
        print("Summary: Network/connection failure reaching --base-url.")
        print("Consider next (for Sara): Verify the local server is running and check --base-url.")
        sys.exit(2)
