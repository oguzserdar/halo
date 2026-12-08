#!/usr/bin/env python3
"""Scan every tracked file for names and paths from private folders. Patterns come from a file that is never
published (default .private/leak_patterns.txt, or LEAK_PATTERNS). Two controls run first: a pattern that must hit
a tracked file, and a planted private name that the scan must catch, so an empty result cannot pass by accident."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def scan(files, patterns):
    hits = []
    for f in files:
        try:
            text = f.read_text(errors="replace").lower()
        except IsADirectoryError:
            continue
        for p in patterns:
            if p in text:
                line = next(i for i, ln in enumerate(text.splitlines(), 1) if p in ln)
                hits.append((str(f.relative_to(f.anchor)) if not f.is_relative_to(ROOT) else
                             str(f.relative_to(ROOT)), line, p))
    return hits


def main():
    pfile = Path(os.environ.get("LEAK_PATTERNS", ROOT / ".private/leak_patterns.txt"))
    patterns = [ln.strip().lower() for ln in pfile.read_text().splitlines() if ln.strip() and not ln.startswith("#")]
    tracked = [ROOT / p for p in subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True,
                                                 text=True, check=True).stdout.splitlines()]
    # Control 1: the scanner reads tracked files (this string is in tasks/priority_encoder8/ref.v).
    assert scan(tracked, ["module priority_encoder8"]), "control 1 failed: scanner found nothing it must find"
    # Control 2: a planted private name is caught.
    with tempfile.TemporaryDirectory() as tmp:
        planted = Path(tmp) / "planted.v"
        planted.write_text("// copied from " + patterns[0].upper() + "\n")
        assert scan([planted], patterns), "control 2 failed: a planted private name was not caught"
    hits = scan(tracked, patterns)
    print(f"{len(patterns)} patterns x {len(tracked)} tracked files: {len(hits)} hit(s); controls 1 and 2 passed")
    for h in hits:
        print("LEAK", *h)
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
