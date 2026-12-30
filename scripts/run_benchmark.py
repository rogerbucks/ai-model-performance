#!/usr/bin/env python3
"""Zero-dependency OpenAI-compatible benchmark runner (solo vs. Playbook v0.4).

Works with any local or cloud OpenAI-compatible server (e.g., oMLX, vLLM,
llama.cpp, Ollama) without external Python packages. Includes a streaming
repetition-loop circuit breaker, max_tokens ceiling, and wall-clock timeout.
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

# Kept verbatim as Playbook v0.4 for apples-to-apples cross-model comparisons.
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


def detect_repetition_loop(text, min_period=80, max_period=2000, min_repeats=3):
    """Detect consecutive verbatim repeating blocks near the end of `text`.

    Handles a truncated final copy (up to `max_period` chars short of closing).
    Returns dict with detected, repeat_count, period_chars, block_start, block_end.
    """
    empty = {
        "detected": False,
        "repeat_count": 0,
        "period_chars": 0,
        "block_start": -1,
        "block_end": -1,
    }
    n = len(text)
    if n < min_period * min_repeats:
        return empty

    probe_len = min_period
    max_back = min(max_period, n - min_period * 2)
    step = probe_len

    for back in range(0, max_back + 1, step):
        anchor_end = n - back
        probe_start = anchor_end - probe_len
        if probe_start < min_period:
            break
        probe = text[probe_start:anchor_end]
        search_lo = max(0, probe_start - max_period)
        search_hi = probe_start - min_period + probe_len
        # Find previous matches from closest (smallest period) to farthest.
        pos = search_hi
        while True:
            prev = text.rfind(probe, search_lo, pos)
            if prev == -1:
                break
            period = probe_start - prev
            pos = prev
            if period < min_period or period > max_period:
                continue
            if anchor_end - 2 * period < 0:
                continue
            if text[anchor_end - period : anchor_end] != text[anchor_end - 2 * period : anchor_end - period]:
                continue

            # Expand backward to true start of the repeating region.
            b_start = anchor_end - 2 * period
            while b_start > 0 and text[b_start - 1] == text[b_start - 1 + period]:
                b_start -= 1

            # Expand forward across full repeats and any partial matching tail.
            aligned_end = anchor_end
            while aligned_end < n and text[aligned_end] == text[aligned_end - period]:
                aligned_end += 1

            repeat_count = (aligned_end - b_start) // period
            if repeat_count >= min_repeats:
                full_end = b_start + repeat_count * period
                return {
                    "detected": True,
                    "repeat_count": repeat_count,
                    "period_chars": period,
                    "block_start": b_start,
                    "block_end": full_end,
                }
    return empty


def collapse_repetition_loop(text, loop_info):
    """Collapse consecutive duplicate blocks for readable blind-review packets."""
    if not loop_info or not loop_info.get("detected"):
        return text
    b_start = loop_info["block_start"]
    b_end = loop_info["block_end"]
    period = loop_info["period_chars"]
    repeats = loop_info["repeat_count"]
    omitted = repeats - 1
    prefix = text[:b_start]
    first_copy = text[b_start : b_start + period].rstrip()
    tail = text[b_end:].lstrip("\n")
    note = (
        f"\n\n<details>\n"
        f"<summary>Collapsed verbatim repetition loop ({omitted} additional identical "
        f"copies omitted; {period}-char block repeated {repeats}x)</summary>\n\n"
        f"Raw output is preserved in the corresponding `*_run.json` file.\n"
        f"</details>\n"
    )
    if tail:
        return f"{prefix}{first_copy}{note}\n{tail}"
    return f"{prefix}{first_copy}{note}"


def api_get(base_url, path, api_key):
    url = base_url.rstrip("/") + path
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key}"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def api_chat(
    base_url,
    model,
    messages,
    api_key,
    temperature=0.2,
    max_tokens=2048,
    max_seconds=180,
    stream=True,
    frequency_penalty=None,
    presence_penalty=None,
    loop_repeats=3,
):
    url = base_url.rstrip("/") + "/chat/completions"
    body = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": bool(stream),
    }
    if frequency_penalty is not None:
        body["frequency_penalty"] = frequency_penalty
    if presence_penalty is not None:
        body["presence_penalty"] = presence_penalty

    payload = json.dumps(body).encode("utf-8")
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
    deadline = t0 + max_seconds
    sock_timeout = max(5, min(30, max_seconds))
    chunks = []
    aborted_reason = None
    streamed = False
    loop_info = detect_repetition_loop("")
    last_check_len = 0

    with urllib.request.urlopen(req, timeout=sock_timeout) as resp:
        ctype = (resp.headers.get("Content-Type") or "").lower()
        if "text/event-stream" in ctype:
            streamed = True
            while True:
                if time.monotonic() >= deadline:
                    aborted_reason = "wall_clock_timeout"
                    break
                raw_line = resp.readline()
                if not raw_line:
                    break
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line or line.startswith(":") or not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    event = json.loads(data_str)
                except json.JSONDecodeError:
                    continue
                choices = event.get("choices") or []
                if not choices:
                    continue
                delta = choices[0].get("delta") or {}
                piece = delta.get("content")
                if not piece:
                    continue
                chunks.append(piece)
                joined_len = sum(len(c) for c in chunks)
                if joined_len >= 80 * loop_repeats and joined_len - last_check_len >= 80:
                    current = "".join(chunks)
                    last_check_len = len(current)
                    loop_info = detect_repetition_loop(current, min_repeats=loop_repeats)
                    if loop_info["detected"]:
                        aborted_reason = "repetition_loop"
                        break
            text = "".join(chunks)
        else:
            data = json.loads(resp.read().decode("utf-8"))
            text = data["choices"][0]["message"]["content"]
            loop_info = detect_repetition_loop(text, min_repeats=loop_repeats)

    elapsed = round(time.monotonic() - t0, 2)
    if not loop_info["detected"] and len(text) >= 80 * loop_repeats:
        loop_info = detect_repetition_loop(text, min_repeats=loop_repeats)
    meta = {
        "streamed": streamed,
        "aborted_reason": aborted_reason,
        "loop": loop_info,
    }
    return text, elapsed, meta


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
    parser.add_argument("--base-url", default="http://127.0.0.1:8080/v1")
    parser.add_argument(
        "--api-key",
        default=os.environ.get("OMLX_API_KEY") or os.environ.get("OPENAI_API_KEY") or "local",
    )
    parser.add_argument("--model", default="")
    parser.add_argument("--list-models", action="store_true")
    parser.add_argument("--problems", default="C1,C3,C4")
    parser.add_argument("--mode", choices=["solo", "v0.4", "both"], default="both")
    parser.add_argument("--out-dir", default=str(ROOT / "runs" / "latest"))
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--max-seconds", type=int, default=180)
    parser.add_argument("--no-stream", action="store_true", help="Disable SSE streaming.")
    parser.add_argument("--frequency-penalty", type=float, default=None)
    parser.add_argument("--presence-penalty", type=float, default=None)
    parser.add_argument("--loop-repeats", type=int, default=3)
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

    stream = not args.no_stream
    if args.dry_run:
        plan = {
            "base_url": args.base_url,
            "model": args.model or "<unset>",
            "mode": args.mode,
            "problems": selected,
            "out_dir": args.out_dir,
            "max_tokens": args.max_tokens,
            "max_seconds": args.max_seconds,
            "stream": stream,
            "frequency_penalty": args.frequency_penalty,
            "presence_penalty": args.presence_penalty,
            "loop_repeats": args.loop_repeats,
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
    aborts = 0
    loops = 0

    chat_kwargs = {
        "max_tokens": args.max_tokens,
        "max_seconds": args.max_seconds,
        "stream": stream,
        "frequency_penalty": args.frequency_penalty,
        "presence_penalty": args.presence_penalty,
        "loop_repeats": args.loop_repeats,
    }

    for pid in selected:
        item = probs[pid]
        prompt = item["prompt"]
        record = {"problem_id": pid, "model": args.model, "mode": args.mode}
        solo_text = ""
        solo_meta = None
        if args.mode in ("solo", "both", "v0.4"):
            solo_text, t_solo, solo_meta = api_chat(
                args.base_url,
                args.model,
                [{"role": "user", "content": prompt}],
                args.api_key,
                **chat_kwargs,
            )
            record["solo"] = {"text": solo_text, "seconds": t_solo, **solo_meta}
            if solo_meta["aborted_reason"]:
                aborts += 1
                print(f"WARN {pid} solo aborted: {solo_meta['aborted_reason']} ({t_solo}s)", file=sys.stderr)
            if solo_meta["loop"]["detected"]:
                loops += 1

        if args.mode in ("v0.4", "both"):
            critic_text, t_crit, crit_meta = api_chat(
                args.base_url,
                args.model,
                [
                    {"role": "system", "content": CRITIC_SYSTEM},
                    {"role": "user", "content": f"Problem:\n{prompt}\n\nCandidate Answer:\n{solo_text}"},
                ],
                args.api_key,
                **chat_kwargs,
            )
            rev_text, t_rev, rev_meta = api_chat(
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
                **chat_kwargs,
            )
            record["critic"] = {"text": critic_text, "seconds": t_crit, **crit_meta}
            record["v0.4"] = {"text": rev_text, "seconds": t_rev, **rev_meta}
            for step_name, meta, secs in (("critic", crit_meta, t_crit), ("v0.4", rev_meta, t_rev)):
                if meta["aborted_reason"]:
                    aborts += 1
                    print(f"WARN {pid} {step_name} aborted: {meta['aborted_reason']} ({secs}s)", file=sys.stderr)
                if meta["loop"]["detected"]:
                    loops += 1
            if args.mode == "both":
                display_solo = collapse_repetition_loop(solo_text, solo_meta["loop"] if solo_meta else None)
                display_rev = collapse_repetition_loop(rev_text, rev_meta["loop"])
                write_blind_packet(out_dir, pid, item["title"], prompt, display_solo, display_rev)

        (out_dir / f"{pid.lower()}_run.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        completed.append(pid)

    if not args.quiet:
        print("\n=== SCRIPT REPORT ===")
        print("Status: OK (exit 0)")
        print(
            f"Summary: Completed {len(completed)} problem(s) ({', '.join(completed)}) on {args.model}; "
            f"saved to {out_dir} (loops={loops}, aborts={aborts})."
        )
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
