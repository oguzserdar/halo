#!/usr/bin/env python3
"""Score sample_completions answers by the frozen protocol: a task passes only if its turn ended on its own and
score.py gives reward 1.0; a cut-off or empty answer is a fail. Usage: score_eval.py <verilog checkout> <answers.jsonl>..."""
import json, sys, collections
V = sys.argv[1]; sys.path.insert(0, V)
import os; os.chdir(V)
import score
for path in sys.argv[2:]:
    n = p = cut = empty = 0; fam = collections.Counter(); famn = collections.Counter()
    for line in open(path):
        r = json.loads(line); n += 1
        m = r.get("message") or {}; content = m.get("content") if isinstance(m, dict) else None
        content = content if content is not None else r.get("content") or ""
        fr = r.get("finish_reason"); f = json.load(open(os.path.join(r["task_dir"], "meta.json"))).get("family", "?")
        famn[f] += 1
        if fr != "stop": cut += 1; continue
        if not content.strip(): empty += 1; continue
        if score.score(r["task_dir"], content).get("reward") == 1.0: p += 1; fam[f] += 1
    print(json.dumps({"file": os.path.basename(path), "n": n, "pass": p, "cut": cut, "empty": empty,
                      "per_family": {k: f"{fam[k]}/{famn[k]}" for k in sorted(famn)}}))
