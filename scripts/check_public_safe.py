#!/usr/bin/env python3
"""Public-safety & held-out firewall scanner for ai-model-performance."""
import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent

# Split sensitive literals so this script does not trigger itself.
CHECKS = [
    ("local_path_mac", re.compile("/" + "Users/[A-Za-z0-9._-]+")),
    ("local_path_linux", re.compile("/" + "home/[A-Za-z0-9._-]+")),
    ("local_path_win", re.compile(r"[A-Za-z]:\\" + r"Users\\")),
    ("local_machine_name", re.compile(r"\bmac" + "16\b", re.IGNORECASE)),
    ("secret_openai", re.compile(r"\bsk-" + r"[A-Za-z0-9_-]{16,}")),
    ("secret_gh_pat", re.compile(r"\bgh[po]_" + r"[A-Za-z0-9]{16,}")),
    ("secret_google", re.compile(r"\bAIza" + r"[0-9A-Za-z_-]{20,}")),
    ("secret_aws", re.compile(r"\bAKIA" + r"[0-9A-Z]{16}\b")),
    ("private_key", re.compile("BEGIN [A-Z ]*" + "PRIVATE KEY")),
    # Held-out transfer-test firewall
    ("held_out_h1_leak", re.compile("Room B starts with " + "7 sealed", re.IGNORECASE)),
    ("held_out_h2_leak", re.compile("paid a \\$" + "450 late fee", re.IGNORECASE)),
    ("held_out_h3_leak", re.compile("weekend migration plan for " + "moving 12", re.IGNORECASE)),
    ("held_out_dir_leak", re.compile("transfer_run_" + "h1_h3", re.IGNORECASE)),
]

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
ALLOWED_EMAIL_SUFFIXES = (
    "@users.noreply.github.com",
    "@example.com",
    "@company",
)
SKIP_DIRS = {".git", "__pycache__", ".venv", "runs", "held_out"}


def scan_repo():
    findings = []
    scanned = 0
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        scanned += 1
        rel = str(path.relative_to(ROOT))
        for lineno, line in enumerate(text.splitlines(), start=1):
            for name, pat in CHECKS:
                if pat.search(line):
                    findings.append({"file": rel, "line": lineno, "rule": name})
            for email in EMAIL_RE.findall(line):
                low = email.lower()
                if not any(low.endswith(sfx) for sfx in ALLOWED_EMAIL_SUFFIXES):
                    findings.append({"file": rel, "line": lineno, "rule": "personal_email"})
    return scanned, findings


def main():
    parser = argparse.ArgumentParser(description="Check repo for privacy, secret, and held-out leaks.")
    parser.add_argument("--json", action="store_true", help="Output JSON only.")
    parser.add_argument("--quiet", action="store_true", help="Suppress footer.")
    args = parser.parse_args()

    scanned, findings = scan_repo()
    ok = len(findings) == 0

    if args.json:
        print(json.dumps({"scanned_files": scanned, "findings": findings, "ok": ok}, indent=2))
        sys.exit(0 if ok else 1)

    for f in findings:
        print(f"FAIL {f['file']}:{f['line']} [{f['rule']}]")

    if not args.quiet:
        print("\n=== SCRIPT REPORT ===")
        print(f"Status: {'OK' if ok else 'FAIL'} (exit {0 if ok else 1})")
        print(f"Summary: Scanned {scanned} files; {len(findings)} finding(s).")
        if ok:
            print("Consider next (for Sara): Safe to commit and push after verify_suite.py passes.")
        else:
            print("Consider next (for Sara): Remove flagged lines before committing or pushing.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
