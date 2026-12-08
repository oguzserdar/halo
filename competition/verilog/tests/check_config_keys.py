#!/usr/bin/env python3
"""Check every top-level key of configs/*.yaml against Halo at a pinned commit (read-only, via git show/grep).

A key passes when it is
  HALO      a dataclass field under halo/configs/ at the commit (file:line printed), or
  UPSTREAM  not defined in Halo itself (it comes from transformers' TrainingArguments or TRL's ModelConfig, which are
            not installed here) but an upstream example YAML at the same commit sets it, so Halo's parser is
            known to accept it (example file printed).
Anything else fails. For keys whose value picks a behaviour (VALUE_KEYS), the exact "key: value" line must also
appear in an upstream example at the commit; controls: save_strategy: "no" must be found, a fake value must not. A HALO hit outside grpo_offline.py proves a field of that name exists in Halo's config classes
(OfflineGRPOConfig inherits several of them); the offline-specific keys resolve to grpo_offline.py itself. A control key that must resolve (kl_beta) and one that must not (not_a_real_key) are checked
first, so an empty search cannot pass silently.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def git(checkout, *args):
    return subprocess.run(["git", "-C", str(checkout), *args], capture_output=True, text=True).stdout


def top_keys(path):
    return [m.group(1) for m in re.finditer(r"^([A-Za-z_][A-Za-z0-9_]*):", path.read_text(), re.M)]


def resolve(checkout, commit, key):
    # POSIX classes: git grep -E does not understand \s (an earlier version silently matched nothing).
    out = git(checkout, "grep", "-n", "-E", rf"^[[:space:]]+{key}[[:space:]]*:", commit, "--", "halo/configs/")
    hits = sorted((line for line in out.splitlines() if line), key=lambda h: "grpo_offline.py" not in h)
    if hits:
        _, path, lineno = hits[0].split(":", 3)[:3]
        return "HALO", f"{path}:{lineno}"
    out = git(checkout, "grep", "-l", "-E", rf"^{key}[[:space:]]*:", commit, "--", "examples/")
    files = [line.split(":", 1)[1] for line in out.splitlines() if line]
    if files:
        return "UPSTREAM", files[0]
    return None, None


# Keys whose VALUE selects behaviour from a fixed set: the exact "key: value" line must also appear in an upstream
# example at the commit, or the value must be a Literal choice in halo/configs/.
VALUE_KEYS = ("report_to", "eval_strategy", "save_strategy", "lr_scheduler_type", "loss_type", "moe_balancing",
              "use_peft", "gradient_checkpointing", "use_chunked_grpo_logprobs", "dataloader_drop_last",
              "remove_unused_columns", "save_only_model", "merge_expert_lora_on_save", "generate_eval_examples")


def top_items(path):
    return {m.group(1): m.group(2).split("#")[0].strip()
            for m in re.finditer(r"^([A-Za-z_][A-Za-z0-9_]*):[ \t]*([^\n]*)$", path.read_text(), re.M)}


def value_seen(checkout, commit, key, value):
    pattern = rf"^{key}:[[:space:]]*{re.escape(value)}[[:space:]]*(#.*)?$"
    out = git(checkout, "grep", "-l", "-E", pattern, commit, "--", "examples/")
    files = [line.split(":", 1)[1] for line in out.splitlines() if line]
    if files:
        return files[0]
    if value in ("true", "false"):
        out = git(checkout, "grep", "-n", "-E", rf"^[[:space:]]+{key}:[[:space:]]*bool", commit, "--", "halo/configs/")
        if out.strip():
            return "halo bool field " + ":".join(out.splitlines()[0].split(":")[1:3])
    bare = value.strip('"')
    out = git(checkout, "grep", "-n", "-F", f'"{bare}"', commit, "--", "halo/configs/grpo_offline.py",
              "halo/configs/script_arguments.py")
    return ("halo literal " + ":".join(out.splitlines()[0].split(":")[1:3])) if out.strip() and bare.isalpha() \
        and key in ("loss_type", "moe_balancing") else None


def main():
    if len(sys.argv) < 2 and not os.environ.get("HALO_CHECKOUT"):
        sys.exit("usage: check_config_keys.py <halo checkout> [commit]  (or set HALO_CHECKOUT)")
    checkout = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ["HALO_CHECKOUT"])
    commit = sys.argv[2] if len(sys.argv) > 2 else "80c3e90"
    assert resolve(checkout, commit, "kl_beta")[0] == "HALO", "control: kl_beta must resolve (search is broken)"
    assert resolve(checkout, commit, "not_a_real_key")[0] is None, "control: a fake key must not resolve"
    assert value_seen(checkout, commit, "save_strategy", '"no"'), "control: save_strategy: \"no\" must be found"
    assert not value_seen(checkout, commit, "report_to", "none_such"), "control: a fake value must not be found"
    bad = 0
    for cfg in sorted((ROOT / "configs").glob("*.yaml")):
        print(f"== {cfg.name}")
        for key in top_keys(cfg):
            kind, where = resolve(checkout, commit, key)
            if kind is None:
                bad += 1
                print(f"  FAIL {key}")
            else:
                print(f"  {kind:8s} {key:32s} {where}")
        for key, value in top_items(cfg).items():
            if key in VALUE_KEYS and value:
                seen = value_seen(checkout, commit, key, value)
                if seen is None:
                    bad += 1
                    print(f"  FAIL value {key}: {value} (no upstream example uses it)")
                else:
                    print(f"  VALUE    {key}: {value:24s} {seen}")
    print(f"{bad} unresolved key(s) or value(s)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
