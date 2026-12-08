#!/usr/bin/env python3
"""Isolation: load every active task set and archived manifest together and decide whether training or development
can see evaluation.

    python3 isolation.py --report data/isolation-report.json [--sets isolation_sets.json] [--workers 2]

The registry (isolation_sets.json) lists the active sets by role, each with its expected item count (train,
hand-train, official, hand-heldout, val, dev; every role present, val non-empty, the two hand sets exactly once), and
the archived manifests under "historical". There is no flag that leaves a set out, and every folder and
*.manifest.jsonl under items/ must be registered.

Two verdicts, both in the report:

  active      pass or fail; the exit status (1 on fail). It covers the active sets only and fails on: an
              unregistered, missing, incomplete or unverifiable set; a set whose count, header role or family split
              is wrong; a malformed registry; and every finding below.
  historical  "none" or "exposure recorded". The archived manifests are history: they are never edited and never
              fail the run. Their identities and operations found in active sets are recorded here.

Findings, by category (each a separate section of the report):

  train_vs_held     training (train, hand-train) against everything held (official, hand-heldout, val, dev): a
                    shared identity, a training operation (operations.json) on the held side, a function funcdedupe
                    finds shared in any layer (full or partial, output bits included; a bit equal to one input
                    bit or its inverse is skipped only under the registry's named wire rule, wire_bits, and every
                    skipped bit is counted per set pair in the report) except a match the registry
                    pins under allowed_partial, an incomplete search, a pair no layer compared that is not recorded
                    as two different operations, and a text overlap (overlap.compare at the registry threshold).
  dev_vs_hand_heldout  any function match in any layer, full or partial.
  dev_vs_official, val_vs_official  a shared identity, an identity equal up to reset polarity, and a full match in
                    either direction (one design supplies the other's whole output) or an equal machine.
  val_vs_hand_heldout  the same full-either-way matches (validation drives training decisions).
  official_vs_hand_heldout  measured and reported (full_either_way), never failing: it limits how independent the two
                    scores are. Partial matches and the coverage are recorded; common
                    width is not run (both sides are drawn from the same held-out families, so equal variants at a
                    shared width are expected).
  In every held-vs-held category a same-operation pair no layer compared is recorded as decided by interface.
  identity          any generated identity listed by two active sets.

  archives    "intact" or "changed": every archived manifest against the sha256 the registry pins for it
              (historical.pinned), reported apart from the active verdict; a changed archive is not loaded.

verify_report(report_path, taskset) raises IsolationError unless the report has an active pass and intact archives,
was made by this checker (a digest of its sources) from these definitions (operations.json, splits.json) and this
registry file, covers exactly the registry's six-role roster with counts in range, every set still loads with the
role, count and digest (manifest header included) recorded, the given set is among them, and nothing unregistered has
appeared under items/.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import funcdedupe
import overlap
from score import share_process_group
from tasksets import (
    HAND,
    ROOT,
    TaskSet,
    display_path,
    load_taskset,
    read_generated,
    read_manifest,
    read_rows,
    resolve_dir,
    resolve_recorded,
    role_problems,
)
from vgen.families import FAMILIES, refusal
from vgen.items import identity

REGISTRY = ROOT / "isolation_sets.json"
# The code whose behaviour decides a verdict, and the definitions it reads; a report is bound to both digests.
# tasks/ holds the hand goldens vgen.machines builds the hand-train machine tables from; gen_bench.py and benchlib.py
# build every bench the checks read.
CHECKER = ("isolation.py", "funcdedupe.py", "overlap.py", "tasksets.py", "score.py", "gen_bench.py", "benchlib.py",
           "vgen", "tasks")
DEFINITIONS = ("operations.json", "splits.json")
ROLES = ("train", "hand-train", "official", "hand-heldout", "val", "dev")
TRAIN_SIDE = ("train", "hand-train")
# Held-vs-held categories: (name, evals role, reference role, mode); held_pair describes the modes.
HELD_PAIRS = (("dev_vs_hand_heldout", "hand-heldout", "dev", "any"),
              ("dev_vs_official", "dev", "official", "full"),
              ("val_vs_official", "val", "official", "full"),
              ("val_vs_hand_heldout", "hand-heldout", "val", "full"),
              ("official_vs_hand_heldout", "hand-heldout", "official", "record"))
FULL_CATEGORIES = tuple(name for name, _, _, mode in HELD_PAIRS if mode == "full")
HELD_SIDE = ("official", "hand-heldout", "val", "dev")
HEADER_ROLE = {"train": "train", "hand-train": "hand-train", "official": "eval", "hand-heldout": "hand-heldout",
               "val": "val", "dev": "dev"}
HELD_PAIR_LAYERS = ("same_shape", "fsm")


class IsolationError(ValueError):
    """A report that does not show the given set isolated as it is now."""


def registry_problems(registry: dict) -> list[dict]:
    """Every way the registry itself is malformed: a missing or unknown role, an empty train, official or val role,
    a hand set missing or listed elsewhere, an entry without an expected count, a set listed twice."""
    out = []
    active = registry.get("active")
    if not isinstance(active, dict):
        return [{"kind": "registry", "error": "no active section"}]
    for role in set(active) - set(ROLES):
        out.append({"kind": "registry", "error": f"unknown role {role!r}"})
    seen = set()
    for role in ROLES:
        entries = active.get(role)
        if not entries:
            out.append({"kind": "registry", "error": f"role {role} is missing or empty"})
            continue
        for entry in entries:
            spec = entry.get("set")
            if spec in seen:
                out.append({"kind": "registry", "error": f"{spec} is listed twice"})
            seen.add(spec)
            if role in HAND and spec != role or role not in HAND and spec in HAND:
                out.append({"kind": "registry", "error": f"{spec} is listed under {role}"})
            count, lo, hi = entry.get("count"), entry.get("min"), entry.get("max")
            if not (type(count) is int and count > 0 and lo is None and hi is None
                    or count is None and type(lo) is int and type(hi) is int and 0 < lo <= hi):
                out.append({"kind": "registry", "error": f"{spec}: give a positive count, or min and max"})
    for role in ROLES:
        if len(active.get(role) or []) > 1:
            out.append({"kind": "registry", "error": f"role {role} lists {len(active[role])} sets; each role holds "
                                                     "exactly one (a fresh set gets its own registry file)"})
    for role in HAND:
        if [e.get("set") for e in active.get(role, [])] != [role]:
            out.append({"kind": "registry", "error": f"{role} must be listed exactly once, under {role}"})
    wire = registry.get("wire_bits")
    if not (isinstance(wire, dict) and set(wire) == {"rule", "applies_to", "skip"} and isinstance(wire["rule"], str)
            and wire["rule"].strip() and wire["applies_to"] == "all layers" and type(wire["skip"]) is bool):
        out.append({"kind": "registry", "error": "wire_bits must be {rule: text, applies_to: \"all layers\", skip: "
                                                 "true or false}"})
    hist = registry.get("historical", {})
    if set(hist.get("pinned", {})) != set(hist.get("manifests", [])) or not all(
            re.fullmatch(r"[0-9a-f]{64}", str(v)) for v in hist.get("pinned", {}).values()):
        out.append({"kind": "registry", "error": "historical.pinned must give the sha256 of exactly every archive"})
    if not registry.get("historical", {}).get("manifests"):
        out.append({"kind": "registry", "error": "historical lists no archived manifest"})
    return out


def registered_paths(registry: dict) -> set[Path]:
    active = registry.get("active", {})
    paths = {resolve_dir(e["set"]) for role in ROLES for e in active.get(role, []) if e.get("set") not in HAND}
    return paths | {resolve_dir(m) for m in registry.get("historical", {}).get("manifests", [])}


def unregistered(registry: dict, items: Path) -> list[str]:
    """Folders and archived manifests under ``items`` the registry does not name."""
    known = registered_paths(registry)
    found = [display_path(p) for p in sorted(items.iterdir()) if p.is_dir() and p.resolve() not in known
             and any(q.is_dir() or q.name == "manifest.jsonl" for q in p.iterdir())]
    found += [display_path(m) for m in sorted(items.rglob("*.manifest.jsonl")) if m.resolve() not in known]
    return found


def count_ok(entry: dict, n: int) -> bool:
    return n == entry["count"] if "count" in entry and entry["count"] is not None else entry["min"] <= n <= entry["max"]


def load_active(registry: dict, problems: list) -> dict[str, list[TaskSet]]:
    """role -> [TaskSet] for every registered set that loads; every load, count and role problem is appended."""
    sets = {role: [] for role in ROLES}
    for role in ROLES:
        for entry in registry.get("active", {}).get(role, []):
            spec = entry.get("set")
            try:
                taskset = load_taskset(spec) if spec in HAND else read_generated(spec, partial=True)
            except (ValueError, OSError, TypeError) as e:
                problems.append({"kind": "unloadable", "set": spec, "role": role, "error": str(e)})
                continue
            if not taskset.complete:
                problems.append({"kind": "incomplete", "set": taskset.name, "role": role, "items": len(taskset.tasks),
                                 "error": "no manifest.jsonl: an interrupted run, never a complete set"})
            elif taskset.role != HEADER_ROLE[role]:
                problems.append({"kind": "header_role", "set": taskset.name, "registered": role,
                                 "header": taskset.role})
            want = {k: entry.get(k) for k in ("count", "min", "max") if entry.get(k) is not None}
            if want and not count_ok(entry, len(taskset.tasks)):
                problems.append({"kind": "count", "set": taskset.name, "role": role, "items": len(taskset.tasks),
                                 "expected": want})
            # A saved item the generator would refuse today (a machine equal to a hand-train machine, a refused shape)
            # fails the run, whenever the set was generated.
            refused = [f"{t.id}: {why}" for t in taskset.tasks if t.params
                       if (why := refusal(FAMILIES[t.family], json.loads(t.params)))]
            if refused:
                problems.append({"kind": "refused", "set": taskset.name, "role": role, "items": refused})
            wrong = role_problems(taskset, {"official": "eval"}.get(role, role))
            if wrong:
                problems.append({"kind": "family_role", "set": taskset.name, "role": role, "count": len(wrong),
                                 "items": wrong})
            sets[role].append(taskset)
    return sets


def archive_integrity(registry: dict) -> dict:
    """archived manifest -> {"pinned", "sha256" (None when unreadable), "intact"}: every archive against the digest the
    registry pins for it."""
    pinned = registry.get("historical", {}).get("pinned", {})
    out = {}
    for m in registry.get("historical", {}).get("manifests", []):
        try:
            sha = file_sha256(resolve_dir(m))
        except OSError:
            sha = None
        out[m] = {"pinned": pinned.get(m), "sha256": sha, "intact": sha is not None and sha == pinned.get(m)}
    return out


def load_historical(registry: dict, archives: dict) -> dict:
    """archived manifest -> [Listed] for every intact archive that loads; a failure is recorded in ``archives``."""
    out = {}
    for m, state in archives.items():
        if not state["intact"]:
            continue
        try:
            out[m] = read_manifest(resolve_dir(m))[1]
        except (ValueError, OSError) as e:
            state.update(intact=False, error=str(e))
    return out


def side(sets: dict, roles: tuple) -> list[TaskSet]:
    return [ts for role in roles for ts in sets[role]]


def identity_collisions(sets: dict) -> list[dict]:
    """Generated identities listed by two active sets, with the roles involved."""
    where = {}
    for role in ROLES:
        for ts in sets[role]:
            for t in ts.tasks:
                if t.params:
                    where.setdefault(t.id, []).append((role, ts.name))
    return [{"id": i, "sets": sorted(n for _, n in rows), "roles": sorted({r for r, _ in rows})}
            for i, rows in sorted(where.items()) if len({n for _, n in rows}) > 1]


def operation_collisions(train: list[TaskSet], held: list[TaskSet]) -> list[dict]:
    """Per training operation found on the held side: its held items and the training sets computing it."""
    train_ops = {}
    for ts in train:
        for t in ts.tasks:
            train_ops.setdefault(t.operation, set()).add(ts.name)
    found = {}
    for ts in held:
        for t in ts.tasks:
            if t.operation in train_ops:
                found.setdefault(t.operation, []).append(f"{ts.name}/{t.id}")
    return [{"operation": op, "train_sets": sorted(train_ops[op]), "held_items": sorted(rows), "count": len(rows)}
            for op, rows in sorted(found.items())]


BIT = re.compile(r"(~?)(\w+)\[(\d+)\]")
SWAPPED = {"lt": "gt", "gt": "lt", "le": "ge", "ge": "le", "eq": "eq", "ne": "ne"}


def compare_relation(t: funcdedupe.Design, port: str, inputs: dict, e: funcdedupe.Design) -> str | None:
    """The relation of the held design's operands (its declared inputs, in order) that a generated compare item's
    output port computes under the match's input mapping (training input -> held input): its ports follow
    params["flags"] in order, and with the operands swapped lt reads as gt. None unless the mapping takes the
    comparator's two inputs onto exactly the held design's two inputs."""
    if t.family != "compare" or not t.params or len(t.inputs) != 2 or len(e.inputs) != 2:
        return None
    names = [n for n, _ in t.outputs]
    if port not in names or set(inputs) != {n for n, _ in t.inputs}:
        return None
    rel = json.loads(t.params)["flags"][names.index(port)]
    order = [inputs[n] for n, _ in t.inputs]
    if order == [n for n, _ in e.inputs]:
        return rel
    if order == [n for n, _ in reversed(e.inputs)]:
        return SWAPPED[rel]
    return None


def side_of(name: str, family: str, params: str, rule_items: list, rule_family: str, rule_params: dict) -> bool:
    """A design named in the rule's item list, or a generated design of the rule's family with the rule's params."""
    if name in rule_items:
        return True
    p = json.loads(params) if params else None
    return p is not None and family == rule_family and all(p.get(k) == v for k, v in rule_params.items())


def parity_complemented(family: str, params: dict) -> bool:
    """Whether a counting design's bit 0 is the complement of the parity of its inputs: a zeros-count of odd width."""
    return family == "bitcount" and params.get("count") == "zeros" and params["n"] % 2 == 1


def declared_bit(d: funcdedupe.Design, text: str) -> tuple[bool, str, int] | None:
    """(complemented, port, bit) of a reported bit "port[i]" or "~port[i]" when ``d`` declares that port with more
    than i bits, else None."""
    m = BIT.fullmatch(text)
    if m is None:
        return None
    widths = dict(d.outputs)
    port, bit = m[2], int(m[3])
    return (m[1] == "~", port, bit) if port in widths and bit < widths[port] else None


def held_bit_ok(rule: dict, e: funcdedupe.Design, text: str) -> bool:
    """A held bit the rule names: listed by name for a named item, else the one output port of a generated design of
    the rule's family, at the rule's bit; never complemented, always declared."""
    got = declared_bit(e, text)
    if got is None or got[0]:
        return False
    if e.name in rule["held"]:
        return text in rule["held_bits"]
    return len(e.outputs) == 1 and got[1] == e.outputs[0][0] and got[2] == rule["held_bit"]


def train_bit_ok(rule: dict, t: funcdedupe.Design, text: str, inputs: dict, e: funcdedupe.Design) -> bool:
    """A training bit the rule allows, in the polarity the rule allows, on a port ``t`` declares."""
    got = declared_bit(t, text)
    if got is None:
        return False
    complemented, port, bit = got
    if rule["kind"] == "less_than":
        return (dict(t.outputs)[port] == 1 and bit == 0 and
                rule["train_relations"].get(compare_relation(t, port, inputs, e)) == (
                    "complement" if complemented else "equal"))
    if rule["kind"] == "parity":
        if t.name in rule["train"]:
            named = text.lstrip("~") in rule["train_bits"]
        else:
            named = len(t.outputs) == 1 and port == t.outputs[0][0] and bit == rule["train_bit"]
        params = json.loads(t.params) if t.params else {}
        return named and complemented == parity_complemented(t.family, params)
    return False


def mapping_allowed(rule: dict, hit: dict, e: funcdedupe.Design, t: funcdedupe.Design) -> bool:
    """Every hit of one input mapping obeys ``rule``: at least one shared bit, each with a non-empty list of training
    bits; a whole-port equality only of a one-bit port; every bit declared and named by the rule."""
    bits = hit["bits"]
    if not bits or any(not tbits for tbits in bits.values()):
        return False
    widths, twidths = dict(e.outputs), dict(t.outputs)
    if any(widths.get(en) != 1 or f"{en}[0]" not in bits for en in hit["outputs"]):
        return False
    # A record is consistent: a one-bit eval output equal to a one-bit training port (or its complement) is exactly
    # the bit hit on that port, in the same polarity, both ways.
    for en in [en for en in widths if widths[en] == 1 and f"{en}[0]" in bits]:
        ports = set(hit["outputs"].get(en, []))
        one_bit = {b for b in bits[f"{en}[0]"] if twidths.get(b.lstrip("~").split("[")[0]) == 1}
        if any(twidths.get(tp.lstrip("~")) != 1 for tp in ports) or {f"{tp}[0]" for tp in ports} != one_bit:
            return False
    return all(held_bit_ok(rule, e, hbit) and all(train_bit_ok(rule, t, tbit, hit["inputs"], e) for tbit in tbits)
               for hbit, tbits in bits.items())


def allowed_by(layer: str, match: dict, allowed: list, train: dict, held: dict) -> str | None:
    """The name of the registry rule (allowed_partial) that accepts ``match`` found by ``layer``, or None. A rule
    names its layers, its held side (items, or a generated family with parameters, and the one held bit), its
    training side (items, or a generated family with parameters, and the bits or compare relations allowed, each as
    equal or complement), and nothing else is accepted: every hit under every input mapping, and at every shared width
    for a common-width match, must be one the rule names, on a port the design declares. ``train`` and ``held`` map
    design names to Designs."""
    if match["full"]:
        return None
    for rule in allowed:
        if layer not in rule["layers"]:
            continue
        if layer == "common_width":
            if not {"eval_variant", "train_variant", "bits_by_width"} <= match.keys() or not match["bits_by_width"]:
                continue
            efam, erest = match["eval_variant"].split(":", 1)
            tfam, trest = match["train_variant"].split(":", 1)
            if not (side_of(match["eval"], efam, erest, rule["held"], rule.get("held_family"),
                            rule.get("held_params", {}))
                    and side_of("", tfam, trest, rule["train"], rule["train_family"], rule.get("train_params", {}))):
                continue
            if all(mapping_allowed(rule, {"bits": bits, "outputs": {}, "inputs": {}},
                                   funcdedupe.rebuilt(efam, erest, int(w)), funcdedupe.rebuilt(tfam, trest, int(w)))
                   for w, bits in match["bits_by_width"].items()):
                return rule["name"]
            continue
        t, e = train.get(match["train"]), held.get(match["eval"])
        if t is None or e is None or not match.get("mappings"):
            continue
        if not (side_of(e.name, e.family, e.params, rule["held"], rule.get("held_family"), rule.get("held_params", {}))
                and side_of(t.name, t.family, t.params, rule["train"], rule["train_family"],
                            rule.get("train_params", {}))):
            continue
        if all(mapping_allowed(rule, hit, e, t) for hit in match["mappings"]):
            return rule["name"]
    return None


def wire_rule(registry: dict) -> bool:
    """Whether the registry's named wire rule (wire_bits) skips wire bits; a malformed rule is a registry problem."""
    wire = registry.get("wire_bits")
    return isinstance(wire, dict) and wire.get("skip") is True


def wire_report(layers: dict) -> dict:
    """The wire rule's effect on one comparison: every skipped bit (eval design, layer, training sets compared) and
    their count per actual (held set, training set) pair, all layers together."""
    pairs = {}
    for rec in layers.get("wire_bits_skipped", []):
        for tset in rec["against_sets"]:
            key = f"{funcdedupe.set_of(rec['eval'])} vs {tset}"
            pairs[key] = pairs.get(key, 0) + len(rec["bits"])
    return {"applied": layers.get("wire_rule_applied", False), "skipped_bits_by_set_pair": dict(sorted(pairs.items())),
            "skipped_bits": layers.get("wire_bits_skipped", [])}


def designs(sets: list[TaskSet]) -> list:
    return [d for ts in sets for d in funcdedupe.designs_of(ts)]


def matches_of(layers: dict) -> list[dict]:
    return [{"layer": layer, **m} for layer in funcdedupe.BEHAVIOURAL for m in layers[layer]]


def train_vs_held(sets: dict, registry: dict, workers: int) -> tuple[dict, list]:
    """The train_vs_held section and its problems."""
    train, held = side(sets, TRAIN_SIDE), side(sets, HELD_SIDE)
    ops = operation_collisions(train, held)
    problems = [{"kind": "operation", **c} for c in ops]
    section = {"operation": ops}
    tdesigns, hdesigns = designs(train), designs(held)
    if not tdesigns or not hdesigns:
        problems.append({"kind": "function_skipped", "error": "a side has no loadable item"})
        return {**section, "function": None}, problems
    layers = funcdedupe.run_layers(hdesigns, tdesigns, workers, skip_wires=wire_rule(registry))
    by_name, held_by_name = {d.name: d for d in tdesigns}, {d.name: d for d in hdesigns}
    allowed, failing = [], []
    for m in matches_of(layers):
        rule = allowed_by(m["layer"], m, registry.get("allowed_partial", []), by_name, held_by_name)
        (allowed if rule else failing).append({"rule": rule, **m} if rule else m)
    problems += [{"kind": "function", **m} for m in failing]
    problems += [{"kind": "incomplete_search", **i} for i in layers["incomplete_searches"]]
    problems += [{"kind": "coverage_undecided", "pair": row} for row in layers["coverage"]["undecided"]]
    text = overlap.compare(train, held, registry.get("text_threshold", overlap.DEFAULT_THRESHOLD))
    problems += [{"kind": "text", **r} for r in text["flagged"]]
    section.update({"function": {"matches": failing, "allowed_partial_matches": allowed, "layers": layers},
                    "text": text, "wire_bits": wire_report(layers)})
    return section, problems


def flipped(t) -> str | None:
    """The identity of the same item with the other reset polarity, for a family with a reset_low parameter."""
    p = json.loads(t.params) if t.params else {}
    return identity(t.family, {**p, "reset_low": not p["reset_low"]}) if "reset_low" in p else None


def held_pair(name: str, evals: list[TaskSet], ref: list[TaskSet], workers: int, mode: str,
              skip_wires: bool) -> tuple[dict, list]:
    """One held-vs-held category: ``evals`` against ``ref``. mode "any": every function match fails (all layers).
    "full": identities, identities up to reset polarity and full matches in either direction (one design supplies the
    other's whole output: same_shape full or full_reverse, or equal machines) fail. "record": the full-either-way
    matches are measured and reported, nothing fails."""
    any_match = mode == "any"
    problems, section = [], {}
    if mode == "full":
        ref_ids = {t.id: ts.name for ts in ref for t in ts.tasks if t.params}
        same = [f"{ts.name}/{t.id}" for ts in evals for t in ts.tasks if t.id in ref_ids]
        polarity = [{"item": f"{ts.name}/{t.id}", "other": f"{ref_ids[f]}/{f}"} for ts in evals for t in ts.tasks
                    if (f := flipped(t)) in ref_ids]
        problems += [{"kind": "held_identity", "category": name, "item": i} for i in same]
        problems += [{"kind": "held_reset_polarity", "category": name, **p} for p in polarity]
        section.update({"identity": same, "reset_polarity": polarity})
    edesigns, rdesigns = designs(evals), designs(ref)
    if not edesigns or not rdesigns:
        section["function"] = None
        problems.append({"kind": "function_skipped", "category": name, "error": "a side has no loadable item"})
        return section, problems
    layers = funcdedupe.run_layers(edesigns, rdesigns, workers, None if any_match else HELD_PAIR_LAYERS,
                                   skip_wires=skip_wires)
    found = matches_of(layers)
    either = [m for m in found if m["full"] or m.get("full_reverse")]
    failing = found if any_match else either if mode == "full" else []
    problems += [{"kind": "held_function", "category": name, **m} for m in failing]
    if mode == "record":
        section["full_either_way"] = either
    problems += [{"kind": "incomplete_search", "category": name, **i} for i in layers["incomplete_searches"]]
    # Both sides hold the same held-out operations, so a same-operation pair whose interfaces never became candidates
    # is decided by its interface, not left undecided.
    cov = {**layers["coverage"], "decided_by_interface": layers["coverage"]["undecided"], "undecided": []}
    section["function"] = {"failing": failing, "recorded": [m for m in found if m not in failing],
                           "coverage": cov, "layers_run": layers["layers_run"]}
    section["wire_bits"] = wire_report(layers)
    return section, problems


def historical(sets: dict, archived: dict, registry: dict) -> dict:
    """The archived manifests against the active sets: identities found in an active set, archived rows whose
    operation training computes, and which dev items were once official."""
    train_ops = {t.operation for ts in side(sets, TRAIN_SIDE) for t in ts.tasks}
    active_ids = {}
    for role in ROLES:
        for ts in sets[role]:
            for t in ts.tasks:
                if t.params:
                    active_ids.setdefault(t.id, []).append(ts.name)
    out = {}
    for m, rows in archived.items():
        out[m] = {
            "rows": len(rows),
            "identities_in_active_sets": {r.id: sorted(active_ids[r.id]) for r in rows if r.id in active_ids},
            "training_operation": {op: sum(r.operation == op for r in rows)
                                   for op in sorted({r.operation for r in rows} & train_ops)},
        }
    once = {r.id for m in registry.get("historical", {}).get("once_official", []) for r in archived.get(m, [])}
    dev = {ts.name: sorted(t.id for t in ts.tasks if t.id in once) for ts in sets["dev"]}
    exposed = any(v["identities_in_active_sets"] or v["training_operation"] for v in out.values())
    return {"manifests": out, "dev_once_official": dev, "exposure": exposed}


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sources_sha256(paths: tuple) -> str:
    """One digest over files and every .py and .json file under folders (relative to this folder), by path."""
    files = []
    for rel in paths:
        target = ROOT / rel
        files += sorted(f for f in target.rglob("*") if f.suffix in (".py", ".json")) if target.is_dir() else [target]
    digest = hashlib.sha256()
    for f in files:
        digest.update(display_path(f).encode() + b"\0" + bytes.fromhex(file_sha256(f)))
    return digest.hexdigest()


def roster(registry: dict) -> list:
    """[(role, set name as loaded, expected count entry)] in registry order."""
    return [(role, spec if spec in HAND else display_path(resolve_dir(spec)),
             {k: e[k] for k in ("count", "min", "max") if e.get(k) is not None})
            for role in ROLES for e in registry.get("active", {}).get(role, []) for spec in [e.get("set")]]


def check(registry_path: Path, items: Path, workers: int) -> dict:
    """The whole report (see the module docstring)."""
    registry = json.loads(Path(registry_path).read_text())
    problems = registry_problems(registry)
    problems += [{"kind": "unregistered", "path": p} for p in unregistered(registry, items)]
    sets = load_active(registry, problems)
    archives = archive_integrity(registry)
    archived = load_historical(registry, archives)
    ids = identity_collisions(sets)
    problems += [{"kind": "identity", **c} for c in ids]
    tvh, found = train_vs_held(sets, registry, workers)
    problems += found
    held = {}
    for name, evals, ref, mode in HELD_PAIRS:
        held[name], found = held_pair(name, sets[evals], sets[ref], workers, mode, wire_rule(registry))
        problems += found
    hist = historical(sets, archived, registry)
    verdict = {"active": "fail" if problems else "pass",
               "historical": "exposure recorded" if hist["exposure"] else "none",
               "archives": "intact" if all(a["intact"] for a in archives.values()) else "changed"}
    allowed = (tvh.get("function") or {}).get("allowed_partial_matches", [])
    return {
        "verdict": verdict,
        "passed": verdict["active"] == "pass",
        "set_digests": {ts.name: ts.digest for role in ROLES for ts in sets[role]},
        "wire_bits": {"rule": registry.get("wire_bits"),
                      "skipped_bits_by_set_pair": {cat: sec["wire_bits"]["skipped_bits_by_set_pair"]
                                                   for cat, sec in [("train_vs_held", tvh), *held.items()]
                                                   if sec.get("wire_bits")}},
        "allowed_partial_matches": {rule["name"]: {"count": sum(m["rule"] == rule["name"] for m in allowed),
                                                   "matches": [m for m in allowed if m["rule"] == rule["name"]]}
                                    for rule in registry.get("allowed_partial", [])},
        "registry": display_path(registry_path),
        "registry_sha256": file_sha256(registry_path),
        "checker_sha256": sources_sha256(CHECKER),
        "definitions_sha256": sources_sha256(DEFINITIONS),
        "operations_sha256": file_sha256(ROOT / "operations.json"),
        "items_dir": display_path(items),
        "archives": archives,
        "sets": [{"role": role, "name": ts.name, "digest": ts.digest, "items": len(ts.tasks), "complete": ts.complete}
                 for role in ROLES for ts in sets[role]],
        "problem_counts": {k: sum(p["kind"] == k for p in problems) for k in sorted({p["kind"] for p in problems})},
        "problems": problems,
        "identity": ids,
        "train_vs_held": tvh,
        **held,
        "historical": hist,
    }


def summary_of(report: dict) -> dict:
    return {
        "verdict": report["verdict"],
        "sets": {s["name"]: s["items"] for s in report["sets"]},
        "problem_counts": report["problem_counts"],
        "allowed_partial": {name: v["count"] for name, v in report["allowed_partial_matches"].items()},
        "historical": {m: {"rows": v["rows"], "in_active_sets": len(v["identities_in_active_sets"]),
                           "training_operation": v["training_operation"]}
                       for m, v in report["historical"]["manifests"].items()},
    }


def held_roster_problem(report_path) -> str | None:
    """Why the registry a report was made from does not hold the main registry's held-out sets and archives
    unchanged (a pool's own registry must, so its report checked the pool against everything the main one does);
    None when it does."""
    try:
        report = json.loads(Path(report_path).read_text())
        registry = json.loads(resolve_recorded(report["registry"]).read_text())
        main = json.loads(REGISTRY.read_text())
    except (OSError, ValueError, KeyError, TypeError) as e:
        return f"{report_path}: no readable report or registry ({e})"
    if any(registry.get("active", {}).get(r) != main["active"].get(r) for r in HELD_SIDE) \
            or registry.get("historical") != main.get("historical"):
        return f"{report_path}: its registry does not hold {display_path(REGISTRY)}'s held-out sets and archives unchanged"
    return None


def verify_report(report_path, taskset: TaskSet, registry_path: Path | None = None, items: Path | None = None) -> None:
    """Raise IsolationError unless the report at ``report_path`` shows an active pass with intact archives, that
    nothing in it contradicts, was made by this checker (source digest) from these definitions (operations.json,
    splits.json) and its registry file (exactly the six roles, one set each, unchanged), covers that roster with counts
    in range and each generated set made as the registry requires (seed, exclusions, dev source), every set still
    loading with the role, count and digest (manifest header included) the report records and agreeing with its
    evidence (summary counts, identities, operations, coverage of every design pair), lists ``taskset`` at its
    current digest, and nothing unregistered has appeared in its items folder; the archives must still match their
    pinned digests. ``registry_path`` and ``items`` default to the ones the report names, so a fresh set's own
    registry and report verify the same way; a set the main registry (isolation_sets.json) lists, hand sets included,
    verifies only against a report made from the main registry."""
    try:
        report = json.loads(Path(report_path).read_text())
        registry_path = Path(registry_path) if registry_path is not None else resolve_recorded(report["registry"])
        items = Path(items) if items is not None else resolve_recorded(report["items_dir"])
        registry = json.loads(registry_path.read_text())
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise IsolationError(f"{report_path}: no readable isolation report or registry ({e})") from e
    main = {name for _, name, _ in roster(json.loads(REGISTRY.read_text()))}
    if taskset.name in main and registry_path.resolve() != REGISTRY.resolve():
        raise IsolationError(f"{taskset.name} is in {display_path(REGISTRY)}: verify it against a report made from "
                             "that registry")
    verdict = report.get("verdict", {})
    if verdict.get("active") != "pass":
        raise IsolationError(f"{report_path}: the active verdict is {verdict.get('active')!r}")
    contradiction = evidence_against_pass(report)
    if contradiction:
        raise IsolationError(f"{report_path}: the verdict says pass but {contradiction}")
    if verdict.get("archives") != "intact" or not all(a["intact"] for a in archive_integrity(registry).values()):
        raise IsolationError(f"{report_path}: an archived manifest does not match its pinned digest")
    for key, now in (("registry_sha256", file_sha256(registry_path)), ("checker_sha256", sources_sha256(CHECKER)),
                     ("definitions_sha256", sources_sha256(DEFINITIONS)),
                     ("operations_sha256", file_sha256(ROOT / "operations.json"))):
        if report.get(key) != now:
            raise IsolationError(f"{report_path}: {key} differs: made by another checker, registry or definitions")
    if registry_problems(registry):
        raise IsolationError(f"{display_path(registry_path)}: {registry_problems(registry)[0]['error']}")
    if set(registry["active"]) != set(ROLES) or {s.get("role") for s in report.get("sets", [])} != set(ROLES):
        raise IsolationError(f"{report_path}: the roles are not exactly {list(ROLES)}")
    conditions = run_conditions(registry)
    if conditions:
        raise IsolationError(f"{report_path}: {conditions}")
    want = roster(registry)
    got = [(s.get("role"), s.get("name")) for s in report.get("sets", [])]
    if sorted(got) != sorted((role, name) for role, name, _ in want):
        raise IsolationError(f"{report_path}: covers {sorted(got)}, the registry's roster is "
                             f"{sorted((role, name) for role, name, _ in want)}")
    counts = {(role, name): entry for role, name, entry in want}
    listed, loaded = {}, {role: [] for role in ROLES}
    for s in report["sets"]:
        role, name = s["role"], s["name"]
        try:
            now = load_taskset(name)
        except (ValueError, OSError) as e:
            raise IsolationError(f"{report_path}: covered set {name} no longer loads ({e})") from e
        if (now.digest, now.role, len(now.tasks)) != (s["digest"], HEADER_ROLE[role], s["items"]) or not s["complete"]:
            raise IsolationError(f"{report_path}: covered set {name} changed since the report (digest, role or count)")
        if not count_ok(counts[(role, name)], len(now.tasks)):
            raise IsolationError(f"{report_path}: {name} holds {len(now.tasks)} items, the registry expects "
                                 f"{counts[(role, name)]}")
        listed[name] = now.digest
        loaded[role].append(now)
    contradiction = evidence_against_sets(report, loaded, registry.get("allowed_partial", []))
    if contradiction:
        raise IsolationError(f"{report_path}: the verdict says pass but {contradiction}")
    if listed.get(taskset.name) != taskset.digest:
        raise IsolationError(f"{report_path}: does not cover {taskset.name} at digest {taskset.digest}")
    extra = unregistered(registry, items)
    if extra:
        raise IsolationError(f"{items}: unregistered since the report: {extra}")


def evidence_against_pass(report: dict) -> str | None:
    """What in a report contradicts an active pass, else None: passed, the problems, and every comparison section,
    which must be present and empty where it would fail (identities, operations, text overlap, function matches,
    incomplete searches, undecided pairs, held identities and reset twins)."""
    def none(value) -> bool:
        return isinstance(value, list) and not value

    if report.get("passed") is not True:
        return f"passed is {report.get('passed')!r}"
    if report.get("problems") or report.get("problem_counts"):
        return f"it lists {len(report.get('problems') or [])} problems"
    if not none(report.get("identity")):
        return "identity is missing or lists identities two active sets share"
    tvh = report.get("train_vs_held")
    if not isinstance(tvh, dict):
        return "train_vs_held is missing"
    function, text = tvh.get("function"), tvh.get("text")
    layers = function.get("layers") if isinstance(function, dict) else None
    checks = {"operation": tvh.get("operation"), "function matches": (function or {}).get("matches"),
              "text flagged": text.get("flagged") if isinstance(text, dict) else None,
              "incomplete searches": layers.get("incomplete_searches") if isinstance(layers, dict) else None,
              "undecided pairs": (layers.get("coverage") or {}).get("undecided") if isinstance(layers, dict) else None}
    for what, value in checks.items():
        if not none(value):
            return f"train_vs_held {what} is missing or not empty"
    summary = text.get("summary") or {}
    if any(summary.get(k) != 0 for k in ("identity_matches", "spec_matches", "flagged")):
        return "the train_vs_held text summary counts a hit its flagged list does not show"
    highest = (summary.get("max_5gram_jaccard") or {}).get("max")
    if highest is not None and not highest < summary.get("threshold", 0):
        return f"the train_vs_held text summary reaches similarity {highest}, at or past its threshold"
    allowed = function.get("allowed_partial_matches")
    if not isinstance(allowed, list) or not all(isinstance(m, dict) and m.get("rule") for m in allowed):
        return "train_vs_held allowed_partial_matches is missing or holds a match with no rule"
    if any(m.get("full") for m in allowed):
        return "train_vs_held allows a full function match by a rule"
    found = sorted(canonical({"layer": layer, **m})
                   for layer in funcdedupe.BEHAVIOURAL for m in layers.get(layer) or [])
    if found != sorted(canonical({k: v for k, v in m.items() if k != "rule"}) for m in allowed):
        return "train_vs_held layers list function matches its allowed list does not hold one for one"
    by_rule = report.get("allowed_partial_matches")
    if not isinstance(by_rule, dict) or {m["rule"] for m in allowed} - set(by_rule):
        return "the allowed_partial_matches summary is missing or omits a rule a match names"
    for name, entry in by_rule.items():
        listed = entry.get("matches") if isinstance(entry, dict) else None
        if not isinstance(listed, list) or entry.get("count") != len(listed) or sorted(map(canonical, listed)) != \
                sorted(canonical(m) for m in allowed if m["rule"] == name):
            return f"the allowed_partial_matches summary of rule {name} disagrees with its matches"
    for name, _, _, _ in HELD_PAIRS:
        section = report.get(name)
        function = section.get("function") if isinstance(section, dict) else None
        if not isinstance(function, dict):
            return f"{name} is missing or has no function comparison"
        held = {"failing": function.get("failing"), "undecided": (function.get("coverage") or {}).get("undecided")}
        if name in FULL_CATEGORIES:
            held.update(identity=section.get("identity"), reset_polarity=section.get("reset_polarity"))
        for what, value in held.items():
            if not none(value):
                return f"{name} {what} is missing or not empty"
    return None


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True)


def pairs_by_family(coverage) -> dict:
    """{(eval family, training family): design pairs} a coverage table accounts for, over every way it decides them."""
    out = {}
    for rows in (coverage or {}).values():
        for row in rows:
            out[(row[0], row[1])] = out.get((row[0], row[1]), 0) + row[-1]
    return out


def family_pairs(evals: list[TaskSet], ref: list[TaskSet]) -> dict:
    """{(eval family, reference family): design pairs} the two sides make."""
    def count(group: list[TaskSet]) -> dict:
        out = {}
        for ts in group:
            for t in ts.tasks:
                out[t.family] = out.get(t.family, 0) + 1
        return out

    return {(e, r): ne * nr for e, ne in count(evals).items() for r, nr in count(ref).items()}


def evidence_against_sets(report: dict, sets: dict, rules: list) -> str | None:
    """What in a report the sets as they load now contradict, else None: an identity two sets share, a training
    operation on the held side, a text comparison over other set sizes, coverage that does not account for exactly
    the design pairs of every family pair the two sides make, and an allowed match the rule it names does not accept
    for those two designs (``rules``: the registry's allowed_partial)."""
    if identity_collisions(sets):
        return f"{len(identity_collisions(sets))} identities are shared by two active sets"
    train, held = side(sets, TRAIN_SIDE), side(sets, HELD_SIDE)
    if operation_collisions(train, held):
        return "a training operation is on the held side"
    n_train, n_held = (sum(len(ts.tasks) for ts in group) for group in (train, held))
    tvh = report["train_vs_held"]
    summary = tvh["text"].get("summary") or {}
    if (summary.get("train"), summary.get("eval")) != (n_train, n_held):
        return (f"the text comparison covers {summary.get('train')} x {summary.get('eval')} items, "
                f"not {n_train} x {n_held}")
    required = {"train_vs_held": (family_pairs(held, train), tvh["function"]["layers"].get("coverage"))}
    for name, evals, ref, _ in HELD_PAIRS:
        required[name] = (family_pairs(sets[evals], sets[ref]), report[name]["function"].get("coverage"))
    for name, (pairs, coverage) in required.items():
        covered = pairs_by_family(coverage)
        if not pairs or covered != pairs:
            wrong = sorted(k for k in pairs.keys() | covered.keys() if pairs.get(k) != covered.get(k))[:3]
            return f"{name} coverage does not account for every design pair of each family pair ({wrong})"
    tasks = {f"{ts.name}/{t.id}": (ts, t) for group in (train, held) for ts in group for t in ts.tasks}
    by_name = {rule["name"]: rule for rule in rules}
    for m in tvh["function"]["allowed_partial_matches"]:
        rule = by_name.get(m["rule"])
        trains = [m.get("train")] if isinstance(m.get("train"), str) else list(m.get("train") or [])
        if rule is None or m.get("eval") not in tasks or not trains or not all(n in tasks for n in trains):
            return f"an allowed match names {m['rule']!r} or items the registry and the sets do not hold"
        designs = {n: funcdedupe.task_design(*tasks[n]) for n in [m["eval"], *trains]}
        if allowed_by(m["layer"], m, [rule], designs, designs) != rule["name"]:
            return f"rule {rule['name']} does not accept the allowed match {m['eval']} / {m['train']}"
    return None


def run_conditions(registry: dict) -> str | None:
    """Each generated set as the run requires it, read from its manifest header: the registry entry's seed, every
    required exclusion manifest recorded at its current sha256, and for a rebuilt set its source manifest at the
    sha256 the registry pins (and the file still has). Each is checked on its own; the first failure, else None."""
    for role in ROLES:
        for entry in registry["active"].get(role, []):
            spec = entry["set"]
            if spec in HAND:
                continue
            if "seed" not in entry or "exclude" not in entry:
                return f"{spec}: the registry gives no seed or required exclusions"
            try:
                header = read_rows(resolve_dir(spec) / "manifest.jsonl")[0]
            except (OSError, ValueError) as e:
                return f"{spec}: no readable manifest ({e})"
            if header.get("seed") != entry["seed"]:
                return f"{spec}: seed {header.get('seed')!r}, the registry requires {entry['seed']}"
            recorded = {display_path(resolve_dir(e["manifest"])): e.get("sha256") for e in header.get("excluded", [])}
            for m in entry["exclude"]:
                path = resolve_dir(m)
                if recorded.get(display_path(path)) != file_sha256(path):
                    return f"{spec}: was not generated excluding {m} at its current sha256"
            source = entry.get("source")
            if source is not None:
                path = resolve_dir(source["manifest"])
                rebuilt = {display_path(resolve_dir(e["manifest"])): e.get("sha256")
                           for e in header.get("rebuilt_from", [])}
                if not source["sha256"] == file_sha256(path) == rebuilt.get(display_path(path)):
                    return f"{spec}: not rebuilt from {source['manifest']} at the pinned sha256 {source['sha256']}"
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sets", type=Path, default=REGISTRY)
    ap.add_argument("--items", type=Path, default=ROOT / "items", help="the folder every set must be registered from")
    ap.add_argument("--report", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    share_process_group()
    funcdedupe.stop_on_sigterm()
    report = check(args.sets, args.items, args.workers)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary_of(report), indent=2))
    sys.exit(0 if report["verdict"]["active"] == "pass" else 1)


if __name__ == "__main__":
    main()
