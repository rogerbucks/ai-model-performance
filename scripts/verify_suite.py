#!/usr/bin/env python3
"""Deterministically verify core benchmark suite (C1, C3, C4), runner guards, and JSONL results."""
import argparse
from datetime import datetime, timedelta, timezone
import itertools
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from run_benchmark import collapse_repetition_loop, detect_repetition_loop  # noqa: E402

REQUIRED_JSONL_KEYS = {
    "run_id",
    "problem_id",
    "set",
    "model",
    "condition",
    "playbook_version",
    "human_minutes",
    "blind_scores",
    "total_score",
    "baseline_score",
    "delta",
    "failure_tags",
    "notes",
}


def verify_c1():
    reviewers = ["Maya", "Liam", "Priya", "Owen"]
    skills = {
        "Maya": {"Security", "Frontend"},
        "Priya": {"Security", "Database"},
        "Liam": {"Database", "Frontend"},
        "Owen": {"Database", "Frontend"},
    }
    slot_req = ["Security", "Database", "Frontend", "Security", "Database"]
    unavailable = {"Maya": {3}, "Liam": {4}, "Owen": {5}, "Priya": set()}

    def is_valid(sched):
        for i, r in enumerate(sched):
            if slot_req[i] not in skills[r] or (i + 1) in unavailable[r]:
                return False
        if any(sched[i] == sched[i + 1] for i in range(4)):
            return False
        if any(sched.count(r) < 1 or sched.count(r) > 2 for r in reviewers):
            return False
        if any(sched[i] in {"Maya", "Owen"} and sched[i + 1] == "Priya" for i in range(4)):
            return False
        if sched.index("Liam") >= sched.index("Owen"):
            return False
        return True

    valid = [list(s) for s in itertools.product(reviewers, repeat=5) if is_valid(s)]
    maya_first = [s for s in valid if s[0] == "Maya"]
    assert valid == [["Priya", "Liam", "Owen", "Maya", "Liam"]]
    assert maya_first == []
    return len(valid)


def verify_c3():
    def buggy_flush(events, ttl_seconds, max_batch, send_fn):
        now = datetime.now()
        kept = []
        for ev in events:
            created = datetime.fromisoformat(ev["ts"].replace("Z", "+00:00"))
            age = (now - created.replace(tzinfo=None)).total_seconds()
            if age <= ttl_seconds:
                kept.append(ev)
        batch = kept[: max_batch - 1]
        events.clear()
        if not batch:
            return 0
        try:
            send_fn(batch)
            return len(batch)
        except RuntimeError:
            return 0

    now_local = datetime.now().replace(microsecond=0).isoformat() + "Z"
    sent = []
    ev1 = [{"id": i, "ts": now_local} for i in range(3)]
    assert buggy_flush(ev1, 3600, 3, lambda b: sent.extend(b)) == 2
    assert len(ev1) == 0  # overflow lost

    ev2 = [{"id": "a", "ts": now_local}, {"id": "b", "ts": now_local}]

    def boom(_b):
        raise RuntimeError("timeout")

    assert buggy_flush(ev2, 3600, 5, boom) == 0
    assert len(ev2) == 0  # failed batch lost

    # Check timezone stripping math explicitly against UTC+10 offset
    utc_ts = datetime(2026, 12, 30, 5, 0, 0, tzinfo=timezone.utc)
    fake_local_utc10 = datetime(2026, 12, 30, 15, 0, 10)  # naive
    age_bug = (fake_local_utc10 - utc_ts.replace(tzinfo=None)).total_seconds()
    assert age_bug == 36010.0
    assert (utc_ts + timedelta(seconds=10) - utc_ts).total_seconds() == 10.0
    return True


def verify_c4():
    users, storage_gb, rate = 5, 120, 0.10
    seats_yr = users * 144.0
    flat_yr = seats_yr + (storage_gb - 50) * rate * 12
    pooled_yr = seats_yr + max(0, storage_gb - 50 * users) * rate * 12
    assert flat_yr == 804.0 and flat_yr / 12 == 67.0
    assert pooled_yr == 720.0 and pooled_yr / 12 == 60.0
    return {"flat_yr": flat_yr, "pooled_yr": pooled_yr}


def verify_runner_guards():
    clean = (
        "Here is a concise schedule analysis verifying every hard constraint cleanly. "
        "Slot 1 goes to Priya, Slot 2 to Liam, Slot 3 to Owen, Slot 4 to Maya, and Slot 5 to Liam. "
        "No reviewer works consecutive slots, everyone works 1 or 2 slots, and Liam strictly precedes Owen."
    )
    assert not detect_repetition_loop(clean)["detected"], "False positive on clean text"

    block = ("**Revised Schedule:**\n" + "Slot 1 Maya, Slot 2 Priya, Slot 3 Owen, Slot 4 Liam, Slot 5 Owen.\n" * 5)
    block = block[:434].ljust(434, ".")
    assert len(block) == 434

    exact_loop = "Intro text before loop.\n\n" + block * 4
    res_exact = detect_repetition_loop(exact_loop)
    assert res_exact["detected"] is True
    assert res_exact["repeat_count"] == 4, f"Expected 4 repeats, got {res_exact}"
    assert res_exact["period_chars"] == 434, f"Expected period 434, got {res_exact}"

    truncated_loop = exact_loop + block[:180] + "\n**"
    res_trunc = detect_repetition_loop(truncated_loop)
    assert res_trunc["detected"] is True, f"Missed truncated loop: {res_trunc}"
    assert res_trunc["repeat_count"] >= 4
    collapsed = collapse_repetition_loop(truncated_loop, res_trunc)
    assert len(collapsed) < len(truncated_loop) // 2
    assert "Collapsed verbatim repetition loop" in collapsed
    return True


def verify_jsonl():
    files = sorted((ROOT / "results").glob("*.jsonl"))
    rows = 0
    for fp in files:
        for idx, raw in enumerate(fp.read_text(encoding="utf-8").splitlines(), start=1):
            if not raw.strip():
                continue
            obj = json.loads(raw)
            missing = REQUIRED_JSONL_KEYS - set(obj.keys())
            assert not missing, f"{fp.name}:{idx} missing keys: {sorted(missing)}"
            if obj["blind_scores"] is not None:
                s = obj["blind_scores"]
                assert sum(s.values()) == obj["total_score"], f"{fp.name}:{idx} score sum mismatch"
            rows += 1
    return len(files), rows


def main():
    parser = argparse.ArgumentParser(description="Verify core benchmark suite and results JSONL.")
    parser.add_argument("--quiet", action="store_true", help="Suppress footer.")
    args = parser.parse_args()

    # Load JSON files
    probs = json.loads((ROOT / "benchmarks/core/problems.json").read_text(encoding="utf-8"))
    keys = json.loads((ROOT / "benchmarks/core/answer_keys.json").read_text(encoding="utf-8"))
    rubric = json.loads((ROOT / "benchmarks/core/rubric.json").read_text(encoding="utf-8"))
    assert set(probs.keys()) == {"C1", "C3", "C4"}
    assert set(keys.keys()) == {"C1", "C3", "C4"}
    assert len(rubric["dimensions"]) == 4

    c1_count = verify_c1()
    verify_c3()
    c4 = verify_c4()
    verify_runner_guards()
    n_files, n_rows = verify_jsonl()

    if not args.quiet:
        print("=== SCRIPT REPORT ===")
        print("Status: OK (exit 0)")
        print(
            f"Summary: Verified C1 (unique={c1_count}), C3 (3 bugs reproduced), "
            f"C4 (flat=${c4['flat_yr']:.2f}/yr, pooled=${c4['pooled_yr']:.2f}/yr), "
            f"runner loop guards (OK), and {n_rows} JSONL row(s) across {n_files} file(s)."
        )
        print("Consider next (for Sara): Core suite is sound; safe to run benchmarks or push.")


if __name__ == "__main__":
    main()
