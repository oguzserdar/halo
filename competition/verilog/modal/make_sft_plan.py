"""Write the modal_G plan for the LoRA SFT at EP2 on 2 x H200 from the built rows' manifest, so its schedule and its
gate inputs are the ones the builder recorded.

    python3 make_sft_plan.py --export <G_SRC export> --passes 2 --out sft-plan.json

Every path is relative to /halo, the export inside the container, and no step changes directory. Step 1 is the render
gate over the rows, the manifest and every source completions file the manifest lists (each must sit inside the
export's competition/verilog folder); step 2 is torchrun with the YAML and the manifest's train overrides verbatim,
which put the output under {run}/sft on the volume. The YAML folds the expert adapters at its one save
(merge_expert_lora_on_save, the only fold Lightning's expert LoRA has: merge_peft_adapters.py refuses them for
nemotron_h and vLLM serves adapters for Inkling 2 only), so {run}/sft/checkpoint-<max_steps> is a full servable model
(about 59 GiB) that stays on the volume for the eval; its unmerged adapter (resume_adapter/) is delivered.

--v2 (SFT v2, lead 5 Dec) builds r2-safety's thinking-on run instead: the V2 config, rows and manifest, the gate
given that config and chat_template_kwargs {"enable_thinking": true}, and training for the config's own
num_train_epochs (packed rows, so the step count is known only in the run; the manifest's unpacked max_steps are not
passed), saving each epoch (save_strategy epoch, save_total_limit at least the epochs). Every checkpoint the run writes
is delivered (the pattern sft/checkpoint-*/resume_adapter, resolved on the volume by modal_G, which checks and records
all of them there) but only the final one is downloaded ("download": "final", owner: the Mac's disk is nearly full);
the epoch evals then
serve those checkpoint steps (make_eval_plan --sft-steps). The v2 plan carries V2_APPROVAL (its owner-approved cap) and
V2_MEMORY_GUARD (modal_G stops the training step past 90% of a GPU's memory); --packing-off writes the variant to
rerun with, the config's packing overridden to false.
"""

import argparse
import hashlib
import json
import re
from pathlib import Path

import sft_quote

VERILOG = "competition/verilog"
CONFIG = f"{VERILOG}/configs/sft-lightning-verilog-lora.yaml"
ROWS = f"{VERILOG}/data/train/lightning_sft.jsonl"
MANIFEST = f"{VERILOG}/data/train/sft_manifest.json"
OUTPUT = "--output_dir={run}/sft"
V2 = {"config": f"{VERILOG}/configs/sft-lightning-verilog-lora-v2.yaml",
      "rows": f"{VERILOG}/data/train/lightning_sft_thinking_v2.jsonl",  # Kimi and base pilot rows (r2-safety e2efc11c)
      "manifest": f"{VERILOG}/data/train/sft_thinking_v2_manifest.json"}
V2_DELIVER = "sft/checkpoint-*/resume_adapter"  # every epoch save the run writes
# SFT v3 (owner, 5 Dec): base-only rejection-sampling rows, 1 epoch, a checkpoint at half the epoch and at its end.
# Names as r2-safety builds them; the cap is the rows' quote (quoted_cap), within modal_G's general limit.
V3 = {"config": f"{VERILOG}/configs/sft-lightning-verilog-lora-v3.yaml",
      "rows": f"{VERILOG}/data/train/lightning_sft_thinking_v3.jsonl",
      "manifest": f"{VERILOG}/data/train/sft_thinking_v3_manifest.json"}
# SFT v4 (owner, 5 Dec): v3's base rows plus Kimi max-effort traces for five families; v3's recipe and launch rules.
V4 = {"config": f"{VERILOG}/configs/sft-lightning-verilog-lora-v4.yaml",
      "rows": f"{VERILOG}/data/train/lightning_sft_thinking_v4.jsonl",
      "manifest": f"{VERILOG}/data/train/sft_thinking_v4_manifest.json"}
# SFT v3full (owner, 5 Dec): every passing base trace of the full step F (pilot 150 + rest 450), v3's recipe. Its
# gate source base-think-full600/base_think_full600.jsonl (305 MB) is gitignored: the plan records every gate
# source's sha256, checked against a SOURCES.sha256 that lists it, and modal_G hashes them again before reserving.
V3FULL = {"config": f"{VERILOG}/configs/sft-lightning-verilog-lora-v3full.yaml",
          "rows": f"{VERILOG}/data/train/lightning_sft_thinking_v3full.jsonl",
          "manifest": f"{VERILOG}/data/train/sft_thinking_v3full_manifest.json"}
# Small test (owner, 5 Dec ~22:00 UTC): v3full's rows plus gpt-oss-120b's simulator-passing answers on the 158 hard
# training questions (step F passes 0 or 1 of 4), teacher rows capped at 25%; v3full's recipe; 1-seed dev vs 110.
V3GPTOSS = {"config": f"{VERILOG}/configs/sft-lightning-verilog-lora-v3gptoss.yaml",
            "rows": f"{VERILOG}/data/train/lightning_sft_thinking_v3gptoss.jsonl",
            "manifest": f"{VERILOG}/data/train/sft_thinking_v3gptoss_manifest.json"}
# The big run (owner, 6 Dec): Lightning's own traces (cap 2 shortest per question) + repair rows + gpt-oss only on
# questions Lightning never solved (1 each); v3full's recipe and its two saves (half and end; owner 6 Dec: four merged
# saves would pass Modal's free 1 TiB of volume storage, so keep 2, the eval picks the better; an early stop still
# leaves a usable model), cap at 2x the measured rate (sft_quote.measured_cap) under its own one-off approval.
V5 = {"config": f"{VERILOG}/configs/sft-lightning-verilog-lora-v5.yaml",
      "rows": f"{VERILOG}/data/train/lightning_sft_thinking_v5.jsonl",
      "manifest": f"{VERILOG}/data/train/sft_thinking_v5_manifest.json",
      # verify_row_passes.py's report: every row's own answer re-scored locally, zero failures, for these rows
      "row_passes": f"{VERILOG}/data/train/sft_thinking_v5_row_passes.json",
      # select_unsolved.py's final output for every task set (after the extra tries), one "tasks" list: the only
      # questions a gpt-oss row may be on
      "unsolved": f"{VERILOG}/data/train/v5_unsolved_final.json"}
QUARTER = set()  # variants saved at each quarter of the epoch (none since 6 Dec: v5 keeps v3full's two saves)
QUARTER_CHECKPOINTS = 4
MEASURED = {"v5"}  # variants whose cap is sft_quote.measured_cap under their own one-off approval
V5_SOURCE = ('owner 6 Dec: "if the test hits ~116 or more go with b, cap at 2x the measured rate"; 6 Dec (after the '
             'test missed): "not giving up on the big run ... big run on lightning\'s own traces at scale"; 6 Dec: '
             'keep 2 checkpoints (half and end), not 4 (Modal volume storage); quote before spend')
# Per question (owner, 6 Dec): at most 2 rows of Lightning's own passes, at most 1 gpt-oss row; repairs uncapped.
V5_ROW_CAPS = {"base": 2, "teacher": 1}  # verify_row_passes.py --max-base-per-question 2 --max-teacher-per-question 1
V5_LIMIT_USD = "28.05"  # owner 7 Dec: "yes to all three: 1) approve v5 training ... new plan sha is fine, cap a few cents different is fine"
# The sha256 of the v5 plan file the owner approved with that amount (canonical JSON, plan_sha256); the launcher runs
# only that plan, so a rebuilt job (other rows, recipe or sets) needs a new approval. None refuses every launch.
V5_PLAN_SHA256 = "3b6ca15f0ba1cbd3651584686bfee7ed7ddaf0b2638d6f5782f81ba37faba1fb"  # build 4, Fable-reviewed 7 Dec
# v6 (owner, 8 Dec): v3full exactly (its rows, manifest and every config setting) with one change, learning_rate
# 1.5e-04 instead of 1.0e-04; its own one-off at 2x the measured rate (the same rule as v5), approved by amount and
# plan sha256 like v5.
V6 = {"config": f"{VERILOG}/configs/sft-lightning-verilog-lora-v6.yaml", "rows": V3FULL["rows"],
      "manifest": V3FULL["manifest"]}
V6_CHANGE = ("learning_rate", "1.0e-04", "1.5e-04")  # the one setting v6 changes from v3full, and its two values
V6_SOURCE = ('owner 8 Dec: "try option 3 once: lr 1e-4 -> 1.5e-4, packed, everything else exactly v3full. measure its '
             'own cap from v3full\'s run time before asking, keep the official seed 1234 fully covered"')
V6_LIMIT_USD = "10.06"  # owner 8 Dec: "then cpu gate and launch v6" (cap measured from v3full's run, quoted $10.06)
V6_PLAN_SHA256 = "bc23c555189e974c818526d7909e159378c8b20113fa1e41823322bbfed46ec8"  # Fable-reviewed candidate, 8 Dec
GPTOSS_TEACHER = f"{VERILOG}/data/train/gptoss-think-hard158x2/openai_gpt-oss-120b.jsonl"  # the Nebius run's answers
HALF = {"v3": V3, "v4": V4, "v3full": V3FULL, "v3gptoss": V3GPTOSS, "v5": V5, "v6": V6}  # 1 epoch, saved at half and end
# (v5 too)
PINNED_SOURCES = {"v3full", "v3gptoss", "v5", "v6"}  # the variants whose plans carry sources_sha256
# Owner, 5 Dec ~17:15 UTC (option A): v3full's quote ($23.79 at the long-row margin) passes the general $15; a one-off
# approval for this job only, bound like v2's (training command, rows sha256, quote) and spent once by the ledger.
V3FULL_SOURCE = ('owner 5 Dec ~17:15 UTC: "one-off cap of 23.79 for this scaled v3 job only. launch it, then the dev '
                 'and val evals on both checkpoints"')
V3FULL_LIMIT_USD = "23.79"
# Owner, 5 Dec ~17:45 UTC: attempt 1 (20261205-101949-2251de) stopped at 90.1% of a GPU's memory; one rerun with the
# guard at 95%, its own one-off $23.79, usable only once attempt 1 is held or settled (modal_G checks the ledger).
V3FULL_RERUN_SOURCE = ('owner 5 Dec ~17:45 UTC: "option 1. guard at 95%, astra checks the one-line change, then rerun '
                       'v3-full with a new one-off cap of 23.79 for this rerun only. same plan, then the four evals"')
V3FULL_MEMORY_GUARD = {"step": "sft-ep2-lora", "fraction": 0.95}
# Owner, 5 Dec ~22:45 UTC: the v3gptoss small test's quote passes the general $15 (v3full's rows alone quote $23.79);
# one-off approval up to $30 for this test run only, single use.
V3GPTOSS_SOURCE = ('owner 5 Dec ~22:45 UTC: "ok on the training cap, one-off up to ~30 for this test run only, real '
                   'bill ~7, stays inside the 220"; 6 Dec ~00:30: "raise to 30.31, go" (the built rows quote $30.31)')
V3GPTOSS_LIMIT_USD = "30.31"
HALF_APPROVALS = {"v3full": (V3FULL_RERUN_SOURCE, V3FULL_LIMIT_USD),
                  "v3gptoss": (V3GPTOSS_SOURCE, V3GPTOSS_LIMIT_USD)}  # variant: (owner's approval, its limit)
V3_CHECKPOINTS = 2  # every HALF variant: a save at half the epoch and one at its end
GENERAL_CAP_USD = "15"  # modal_G.APPROVED_CAP_USD: a plan without an owner approval stays within it
# Owner, 5 Dec ~13:00 UTC: SFT v2 (the f9423555 config) may run up to $25 in all, this job only. The plan's
# approved_cap binds that approval to its training command, the rows' sha256 and their quote (sft_quote at its
# long-row margin, the cap); modal_G checks all of it at launch, and the ledger spends the approval once
# (budget_ledger.reserve_approved).
V2_SOURCE = "owner 5 Dec ~13:00 UTC: SFT v2 (config f9423555) only, up to $25"
V2_LIMIT_USD = "25"
# Owner, 5 Dec ~13:45 UTC: if the packed run trips the memory guard, one packing-off rerun may use up to another $20,
# as one separate job (same checks, same rows): the packing-off plan carries this approval instead, bound the same
# way; modal_G refuses it unless the packed v2 run was stopped by the memory guard and is held or settled.
V2_FALLBACK_SOURCE = "owner 5 Dec ~13:45 UTC: one SFT v2 packing-off rerun after a memory-guard stop, up to $20"
V2_FALLBACK_LIMIT_USD = "20"
# Owner, 5 Dec: stop the training step if a GPU's memory passes 90% of its total, then rerun with packing off.
V2_MEMORY_GUARD = {"step": "sft-ep2-lora", "fraction": 0.9}
GPUS = 2  # EP2 on 2 x H200: the run's torchrun width and the GPUs modal_G must be given


SAFE_PATH = re.compile(r"[A-Za-z0-9._/-]+")


def v5_recipe_problem(config_text: str) -> str | None:
    """Why a v5 config does not train as the owner approved it, None if it does: packed, one epoch with no positive
    max_steps (which would override it), a save at the half and the end, both kept. Checked by the plan builder and
    again by the launcher."""
    max_steps = config_value(config_text, "max_steps")
    wanted = {"packing": "true", "num_train_epochs": "1", "save_steps": "0.5", "save_total_limit": str(V3_CHECKPOINTS)}
    wrong = [k for k, v in wanted.items() if config_value(config_text, k) != v]
    if config_value(config_text, "save_strategy") not in (None, "steps"):
        wrong.append("save_strategy")
    if max_steps is not None and not (max_steps.lstrip("-").isdigit() and int(max_steps) <= 0):
        wrong.append("max_steps")
    return f"the v5 config must pack, train 1 epoch (no positive max_steps), save at the half and end and keep both: {wrong}" if wrong else None


def setting_lines(config_text: str) -> list[str]:
    """A config's setting lines without comments or blank lines, in order."""
    return [line.split("#")[0].rstrip() for line in config_text.splitlines() if line.split("#")[0].strip()]


def v6_recipe_problem(v6_text: str, v3full_text: str) -> str | None:
    """Why the v6 config is not v3full's with exactly V6_CHANGE (every other setting line identical, in order), None if
    it is. Checked by the plan builder and again by the launcher."""
    key, old, new = V6_CHANGE
    want = [f"{key}: {new}" if line == f"{key}: {old}" else line for line in setting_lines(v3full_text)]
    if f"{key}: {old}" not in setting_lines(v3full_text):
        return f"the v3full config no longer sets {key}: {old}"
    if setting_lines(v6_text) != want:
        return f"the v6 config must be the v3full config with only {key} {old} -> {new}"
    return None


def manifest_sources(manifest: dict) -> list[dict]:
    """The source entries of a builder's manifest, or of every part of a merged one (merge_sft_parts.py), each
    completions file once, in order."""
    summaries = [p.get("summary") or {} for p in manifest["parts"]] if "parts" in manifest else [manifest["summary"]]
    seen, out = set(), []
    for summary in summaries:
        for source in summary["sources"]:
            if source["run"]["completions_file"] not in seen:
                seen.add(source["run"]["completions_file"])
                out.append(source)
    return out


def source_paths(export: Path, manifest: dict) -> list[str]:
    """Each source's completions file as a path relative to the export; SystemExit if one lies outside it."""
    paths = []
    for source in manifest_sources(manifest):
        recorded = Path(source["run"]["completions_file"])
        actual = (recorded if recorded.is_absolute() else export / VERILOG / recorded).resolve()
        try:
            rel = actual.relative_to(export.resolve())
        except ValueError:
            raise SystemExit(f"{recorded} is outside the export; copy it into {VERILOG} and rebuild") from None
        if not actual.is_file():
            raise SystemExit(f"{rel} is missing from the export")
        if not SAFE_PATH.fullmatch(str(rel)):  # the gate is one shell command: no name may read as shell syntax
            raise SystemExit(f"{rel}: a source path holds only letters, digits and . _ / - (the gate runs in bash)")
        paths.append(str(rel))
    return paths


def gate_command(export: Path, v2: bool = False, v3: bool = False, v4: bool = False, half: str | None = None) -> str:
    """The render-gate command for the manifest in ``export``: every row, the manifest and every source it lists;
    for v2 or a HALF variant (v3, v4 by flag, any by ``half``), also its config and the thinking chat_template_kwargs (braces doubled: modal_G formats {run})."""
    half = half or ("v4" if v4 else "v3" if v3 else None)
    files = HALF[half] if half else V2 if v2 else None
    rows, manifest = (files["rows"], files["manifest"]) if files else (ROWS, MANIFEST)
    completions = " ".join(f"--completions {p}" for p in source_paths(export, json.loads((export / manifest).read_text())))
    mode = (f""" --sft-config {files['config']} --chat-template-kwargs '{{{{"enable_thinking": true}}}}'"""
            if files else "")
    return (f"python3 {VERILOG}/check_render_tokens.py{mode} {completions} --sft-rows {rows} "
            f"--sft-manifest {manifest}")


def config_value(config_text: str, key: str) -> str | None:
    found = re.search(rf"^{key}:\s*([^\s#]+)", config_text, re.M)
    return found.group(1) if found else None


def quoted_cap(export: Path, files: dict, train: str, epochs: int, limit: str) -> dict:
    """A plan's cap bound to its training command, its rows' sha256 and their quote at sft_quote's long-row margin
    (the cap itself); SystemExit past ``limit``."""
    rows = export / files["rows"]
    chars = sft_quote.row_chars(rows)
    cap = sft_quote.estimate(chars, epochs, sft_quote.LONG_ROW_MARGIN)[1]
    if cap > sft_quote.Decimal(limit):
        raise SystemExit(f"the quote ${cap} at the long-row margin passes ${limit}")
    return {"train": train, "rows_sha256": hashlib.sha256(rows.read_bytes()).hexdigest(), "epochs": epochs,
            "estimate_usd": str(sft_quote.estimate(chars, epochs)[1]), "cap_usd": str(cap)}


def v2_approval(export: Path, train: str, epochs: int, fallback: bool = False) -> dict:
    """The approval record of a v2 plan (the packing-off fallback's own one if ``fallback``): the owner's source and
    limit, the training command, the rows' sha256 and their quote at sft_quote's long-row margin, which is the launch
    cap; SystemExit past the limit."""
    source, limit = (V2_FALLBACK_SOURCE, V2_FALLBACK_LIMIT_USD) if fallback else (V2_SOURCE, V2_LIMIT_USD)
    return {"source": source, "limit_usd": limit, **quoted_cap(export, V2, train, epochs, limit)}


def source_digests(export: Path, paths: list[str]) -> dict[str, str]:
    """{path: sha256} of each gate source (paths relative to the export); SystemExit if a SOURCES.sha256 beside one
    lists it with another digest."""
    digests = {}
    for path in paths:
        file = export / path
        sha = hashlib.sha256()
        with file.open("rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                sha.update(block)
        digests[path] = sha.hexdigest()
        listing = file.parent / "SOURCES.sha256"
        if listing.is_file():
            within = str(Path(path).relative_to(VERILOG)) if path.startswith(f"{VERILOG}/") else path
            for line in listing.read_text().splitlines():
                parts = line.split(None, 1)
                if len(parts) == 2 and parts[1].strip() == within and parts[0] != digests[path]:
                    raise SystemExit(f"{path} has sha256 {digests[path]}, not the {parts[0]} its SOURCES.sha256 lists")
    return digests


def plan_sha256(plan: dict) -> str:
    """sha256 of ``plan`` as canonical JSON (sorted keys, no spaces): what the owner's v5 approval names."""
    return hashlib.sha256(json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def row_passes_problem(export: Path, files: dict) -> str | None:
    """Why the v5 rows lack a clean verify_row_passes.py report: the manifest must be a merge of per-set parts
    (merge_sft_parts.py, each part checked against its own isolation report by the gate), and the report must name
    these rows' and this manifest's sha256, every row, and no failure."""
    manifest = export / files["manifest"]
    if "parts" not in json.loads(manifest.read_text()):
        return f"{files['manifest']} must be a merged manifest (merge_sft_parts.py), its parts checked for isolation"
    path = export / files["row_passes"]
    if not path.is_file():
        return f"{files['row_passes']} is missing: run verify_row_passes.py on the rows"
    report = json.loads(path.read_text())
    rows = export / files["rows"]
    n = sum(1 for line in rows.open() if line.strip())
    if (report.get("rows_sha256"), report.get("manifest_sha256")) != (sha256_of(rows), sha256_of(manifest)):
        return f"{files['row_passes']} was made for other rows or another manifest"
    if report.get("failures") != [] or report.get("rows") != n or report.get("scored") != n:
        return f"{files['row_passes']} does not show all {n} rows scored with no failure"
    if report.get("caps") != V5_ROW_CAPS:
        return f"{files['row_passes']} was not checked with the v5 caps {V5_ROW_CAPS} (verify_row_passes.py)"
    teacher = report.get("teacher") or {}
    unsolved = export / files["unsolved"]
    if not unsolved.is_file():
        return f"{files['unsolved']} is missing: the final unsolved list (select_unsolved.py) gpt-oss rows are bound to"
    if teacher.get("model") != "openai/gpt-oss-120b" or teacher.get("tasks_sha256") != sha256_of(unsolved):
        return (f"{files['row_passes']} was not checked with --teacher-model openai/gpt-oss-120b and "
                f"--teacher-tasks {files['unsolved']}")
    return None


def cap_record(export: Path, half: str, files: dict, train: str, epochs: int, candidate: bool = False) -> dict:
    """A half-epoch plan's cap: {"approved_cap": the owner's approval bound to the quote} for a variant in
    HALF_APPROVALS, else {"quoted_cap": the quote within the general limit}."""
    if half == "v6":
        if V6_LIMIT_USD is None and not candidate:
            raise SystemExit("the v6 approval has no amount yet: build with --candidate for the amount and the plan "
                             "sha256 the owner approves")
        rows = export / files["rows"]
        chars = sft_quote.row_chars(rows)
        cap = sft_quote.measured_cap(chars, epochs)
        limit = V6_LIMIT_USD if V6_LIMIT_USD is not None else str(cap)
        if cap > sft_quote.Decimal(limit):
            raise SystemExit(f"the measured cap ${cap} passes the approved ${limit}")
        return {"approved_cap": {"source": V6_SOURCE, "limit_usd": limit, "train": train,
                                 "rows_sha256": sha256_of(rows), "epochs": epochs,
                                 "estimate_usd": str(sft_quote.estimate(chars, epochs)[1]), "cap_usd": str(cap),
                                 "cap_rule": "measured", "config_sha256": sha256_of(export / files["config"]),
                                 "v3full_config_sha256": sha256_of(export / V3FULL["config"]),
                                 "manifest_sha256": sha256_of(export / files["manifest"])}}
    if half in MEASURED:
        if V5_LIMIT_USD is None and not candidate:
            raise SystemExit("the v5 approval has no amount yet: build with --candidate for the amount and the plan "
                             "sha256 the owner approves")
        problem = row_passes_problem(export, files)
        if problem:
            raise SystemExit(problem)
        rows = export / files["rows"]
        chars = sft_quote.row_chars(rows)
        cap = sft_quote.measured_cap(chars, epochs)
        limit = V5_LIMIT_USD if V5_LIMIT_USD is not None else str(cap)  # a candidate: the amount to approve is the cap
        if cap > sft_quote.Decimal(limit):
            raise SystemExit(f"the measured cap ${cap} passes the approved ${limit}")
        return {"approved_cap": {"source": V5_SOURCE, "limit_usd": limit, "train": train,
                                 "rows_sha256": hashlib.sha256(rows.read_bytes()).hexdigest(), "epochs": epochs,
                                 "estimate_usd": str(sft_quote.estimate(chars, epochs)[1]), "cap_usd": str(cap),
                                 "cap_rule": "measured", "config_sha256": sha256_of(export / files["config"]),
                                 "manifest_sha256": sha256_of(export / files["manifest"]),
                                 "row_passes_sha256": sha256_of(export / files["row_passes"]),
                                 "unsolved_sha256": sha256_of(export / files["unsolved"])}}
    if half in HALF_APPROVALS:
        source, limit = HALF_APPROVALS[half]
        return {"approved_cap": {"source": source, "limit_usd": limit, **quoted_cap(export, files, train, epochs, limit)}}
    return {"quoted_cap": quoted_cap(export, files, train, epochs, GENERAL_CAP_USD)}


def build_plan(export: Path, passes: int | None, v2: bool = False, packing: bool = True, v3: bool = False,
               v4: bool = False, half: str | None = None, candidate: bool = False) -> dict:
    half = half or ("v4" if v4 else "v3" if v3 else None)
    if half:  # the same recipe and launch rules; only the files differ
        files = HALF[half]
        if not (export / files["rows"]).is_file():
            raise SystemExit(f"{files['rows']} must be in the export")
        config = (export / files["config"]).read_text()
        if not re.search(rf"^- {re.escape(files['rows'])}\s", config, re.M):
            raise SystemExit(f"{files['config']} must train {files['rows']} (its dataset), the rows the gate checks")
        epochs, keep = config_value(config, "num_train_epochs"), config_value(config, "save_total_limit")
        if epochs is None or not epochs.isdigit():
            raise SystemExit(f"{files['config']} must set num_train_epochs")
        saves, checkpoints = ("0.25", QUARTER_CHECKPOINTS) if half in QUARTER else ("0.5", V3_CHECKPOINTS)
        if config_value(config, "num_train_epochs") != "1" or config_value(config, "save_steps") != saves or \
                config_value(config, "save_strategy") not in (None, "steps"):
            when = "at each quarter" if half in QUARTER else "at its half and end"
            raise SystemExit(f"{files['config']} must train 1 epoch and save {when} (save_steps: {saves})")
        if keep is None or not keep.isdigit() or int(keep) < checkpoints:
            raise SystemExit(f"{files['config']} must set save_total_limit to at least {checkpoints}, so every save stays")
        if half == "v6" and (problem := v6_recipe_problem(config, (export / V3FULL["config"]).read_text())
                             or ("--packing=false" if not packing else None)):
            raise SystemExit(f"{files['config']}: {problem}")  # the launcher's verify_v6 recipe, the same function
        if half in MEASURED and (problem := v5_recipe_problem(config) or ("--packing=false" if not packing else None)):
            raise SystemExit(f"{files['config']}: {problem}")  # the launcher's verify_v5 recipe, the same function
        packing_off = "" if packing else " --packing=false"  # the variant for a memory-guard stop on packed rows
        train = f"torchrun --nproc_per_node={GPUS} scripts/training/sft.py {files['config']}{packing_off} {OUTPUT}"
        manifest = json.loads((export / files["manifest"]).read_text())
        pinned = {"sources_sha256": source_digests(export, source_paths(export, manifest))} \
            if half in PINNED_SOURCES else {}
        return {"steps": [["render-gate", gate_command(export, half=half)], ["sft-ep2-lora", train]],
                "deliver": [V2_DELIVER], "download": "final", "gpus": GPUS, "checkpoints": checkpoints,
                **cap_record(export, half, files, train, int(epochs), candidate),
                "memory_guard": dict(V3FULL_MEMORY_GUARD if half in ("v3full", "v3gptoss", "v5", "v6") else V2_MEMORY_GUARD),
                **pinned}
    if v2:
        if not (export / V2["rows"]).is_file():
            raise SystemExit(f"{V2['rows']} must be in the export")
        config = (export / V2["config"]).read_text()
        if not re.search(rf"^- {re.escape(V2['rows'])}\s", config, re.M):
            raise SystemExit(f"{V2['config']} must train {V2['rows']} (its dataset), the rows the gate checks")
        epochs, keep = config_value(config, "num_train_epochs"), config_value(config, "save_total_limit")
        if epochs is None or not epochs.isdigit():
            raise SystemExit(f"{V2['config']} must set num_train_epochs: the v2 run trains for the config's epochs")
        if config_value(config, "save_strategy") != "epoch":
            raise SystemExit(f"{V2['config']} must set save_strategy: epoch, a checkpoint per epoch")
        if keep is None or not keep.isdigit() or int(keep) < int(epochs):
            raise SystemExit(f"{V2['config']} must set save_total_limit to at least num_train_epochs ({epochs})")
        packing_off = "" if packing else " --packing=false"
        train = f"torchrun --nproc_per_node={GPUS} scripts/training/sft.py {V2['config']}{packing_off} {OUTPUT}"
        return {"steps": [["render-gate", gate_command(export, v2=True)], ["sft-ep2-lora", train]],
                "deliver": [V2_DELIVER], "download": "final", "gpus": GPUS, "epochs": int(epochs),
                "approved_cap": v2_approval(export, train, int(epochs), fallback=not packing),
                "memory_guard": dict(V2_MEMORY_GUARD)}
    if not packing:
        raise SystemExit("--packing-off is for --v2 or a half-epoch variant")
    manifest = json.loads((export / MANIFEST).read_text())
    overrides = manifest["summary"]["train_overrides"][f"{passes}_passes"]
    if not overrides.endswith(OUTPUT) or not (export / ROWS).is_file():
        raise SystemExit(f"the manifest's overrides must end with {OUTPUT} and {ROWS} must be in the export")
    gate = gate_command(export)
    train = f"torchrun --nproc_per_node={GPUS} scripts/training/sft.py {CONFIG} {overrides}"
    steps = re.search(r"--max_steps=(\d+)", overrides)
    if steps is None:
        raise SystemExit(f"the manifest's overrides name no --max_steps: {overrides}")
    return {"steps": [["render-gate", gate], ["sft-ep2-lora", train]],
            "deliver": [f"sft/checkpoint-{steps.group(1)}/resume_adapter"], "gpus": GPUS}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--export", type=Path, required=True)
    ap.add_argument("--passes", type=int, choices=(2, 3), help="v1: the manifest's passes (v2 uses the config's epochs)")
    ap.add_argument("--v2", action="store_true", help="SFT v2: the thinking rows, the v2 config and its epoch saves")
    ap.add_argument("--packing-off", action="store_true", help="with --v2, --v3 or --v4: the variant with packing false")
    ap.add_argument("--v3", action="store_true", help="SFT v3: the base-only rows, 1 epoch, 2 checkpoints")
    ap.add_argument("--v4", action="store_true", help="SFT v4: v3's rows plus five families' Kimi traces, as v3")
    ap.add_argument("--v3full", action="store_true", help="SFT v3full: every passing base trace of step F, as v3")
    ap.add_argument("--v3gptoss", action="store_true", help="small test: v3full's rows + gpt-oss hard rows, as v3full")
    ap.add_argument("--v5", action="store_true", help="the big run: half and end saves, cap at 2x the measured rate")
    ap.add_argument("--v6", action="store_true", help="v3full with learning_rate 1.5e-04 only, cap at 2x the measured rate")
    ap.add_argument("--candidate", action="store_true",
                    help="with --v5 while no amount is approved: the plan at its own measured cap, printing the amount "
                         "and plan sha256 to approve (V5_LIMIT_USD and V5_PLAN_SHA256); it cannot launch until both "
                         "are set to exactly these")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.candidate and not ((a.v5 and V5_LIMIT_USD is None) or (a.v6 and V6_LIMIT_USD is None)):
        raise SystemExit("--candidate is for --v5 or --v6 while its LIMIT_USD is unset")
    if a.out.exists():
        raise SystemExit(f"{a.out} exists; plans are not overwritten")
    if (a.passes is None) != (a.v2 or a.v3 or a.v4 or a.v3full or a.v3gptoss or a.v5 or a.v6) or \
            a.v2 + a.v3 + a.v4 + a.v3full + a.v3gptoss + a.v5 + a.v6 > 1:
        raise SystemExit("give --passes for v1, or one of --v2, --v3, --v4, --v3full, --v3gptoss, --v5, --v6 alone")
    plan = build_plan(a.export, a.passes, a.v2, not a.packing_off, a.v3, a.v4,
                      "v3full" if a.v3full else "v3gptoss" if a.v3gptoss else "v5" if a.v5 else "v6" if a.v6 else None,
                      a.candidate)
    a.out.write_text(json.dumps(plan, indent=1) + "\n")
    cap = (plan.get("approved_cap") or plan.get("quoted_cap") or {}).get("cap_usd")
    print(a.out, *([f"launch cap ${cap}"] if cap else []), f"plan sha256 {plan_sha256(plan)}")


if __name__ == "__main__":
    main()
