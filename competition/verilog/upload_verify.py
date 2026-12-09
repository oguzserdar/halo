#!/usr/bin/env python3
"""Upload a training run's output folder to a private Hub repo and verify every file and size there.

    HF_TOKEN=<write token for that repo> python3 upload_verify.py <repo id> <run dir> [--prefix DIR] [--adapter-only]
--prefix puts the files under DIR in the repo; --adapter-only uploads each checkpoint's small files and its
resume_adapter/ (the trained LoRA), not the merged weights. Prints "VERIFY OK <files>" only when the run holds at
least one weights file and every selected local file is in the repo at its local size; otherwise
"VERIFY BAD ..." and exit 1. The upload is tried up to three times. The repo must be private.
"""

import argparse
import os
import sys
import time

from huggingface_hub import HfApi

SKIP_DIRS = ("_reference_cache",)
SKIP_FILES = ("optimizer.pt",)
WEIGHTS = (".safetensors", ".bin")


def selected(root: str, adapter_only: bool) -> dict:
    """Relative path -> size of the files to upload."""
    out = {}
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        rel_dir = os.path.relpath(d, root)
        for f in files:
            if f in SKIP_FILES:
                continue
            rel = os.path.normpath(os.path.join(rel_dir, f))
            if adapter_only and f.endswith(WEIGHTS) and "resume_adapter" not in rel.split(os.sep):
                continue
            out[rel] = os.path.getsize(os.path.join(d, f))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("root")
    ap.add_argument("--prefix", default="")
    ap.add_argument("--adapter-only", action="store_true")
    a = ap.parse_args()
    want = selected(a.root, a.adapter_only)
    if not any(p.endswith(WEIGHTS) for p in want):
        print("VERIFY BAD no weights in the selection")
        return 1
    api = HfApi()
    api.create_repo(a.repo, private=True, exist_ok=True)
    if not api.model_info(a.repo).private:
        print(f"VERIFY BAD {a.repo} is not private")
        return 1
    allow = sorted(want)
    for attempt in range(3):
        try:
            api.upload_folder(repo_id=a.repo, folder_path=a.root, path_in_repo=a.prefix or None, repo_type="model",
                              allow_patterns=allow)
            break
        except Exception as error:  # noqa: BLE001 - any upload failure is retried, then reported
            print(f"upload attempt {attempt + 1} failed: {type(error).__name__}: {str(error)[:200]}")
            if attempt == 2:
                print("VERIFY BAD upload failed three times")
                return 1
            time.sleep(30)
    prefix = (a.prefix.strip("/") + "/") if a.prefix else ""
    remote = {f.path: f.size for f in api.list_repo_tree(a.repo, recursive=True) if getattr(f, "size", None) is not None}
    bad = [p for p, size in want.items() if remote.get(prefix + p) != size]
    print(f"VERIFY {'OK' if not bad else 'BAD ' + ' '.join(bad[:5])} {len(want)}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
