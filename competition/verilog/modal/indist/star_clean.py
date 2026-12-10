"""Backup STaR rows (owner, 10 Dec): remove from each verified rationalized debounce pass only the sentences that refer
to the reference/hint; keep the rest of the reasoning and the verified final answer; SFT rows only."""
import json, re, sys, statistics, collections
sys.path.insert(0, ".")
import score
from prompts import task_messages
from tasksets import load_taskset
BROAD = re.compile(r"\b(reference|hint|provided|notes?\b|the user gave|work the task out|own (reasoning|final module|version)|functionally identical|the same logic|slightly differ|already (correct|given)|as given|matches the (module|code)|"
                   r"from scratch|my own (module|version|implementation|code)|given (module|code|solution|implementation)|"
                   r"verified (module|code|solution)|correct (module|code|solution) (is )?(shown|given|above|below))", re.I)
SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9*(`])")
files, out = sys.argv[1:-1], sys.argv[-1]
st = collections.Counter(); rows, kept_frac = [], []; ts = {}
for f in files:
    for l in open(f):
        c = json.loads(l)
        if c.get("finish_reason") != "stop": continue
        t = c.get("emitted_text") or ""
        if "</think>" not in t: continue
        think, content = t.split("</think>", 1)
        if score.score(c["task_dir"], content).get("reward") != 1.0 or "endmodule" not in content: continue
        st["passes"] += 1
        new_lines = []
        for line in think.split("\n"):
            parts = SENT.split(line)
            keep = [p for p in parts if not BROAD.search(p)]
            if len(keep) < len(parts): st["sentences_removed"] += len(parts) - len(keep)
            if keep or not line.strip():
                new_lines.append(" ".join(keep) if len(keep) < len(parts) else line)
        new = re.sub(r"\n{3,}", "\n\n", "\n".join(new_lines)).strip("\n")
        if BROAD.search(new): st["drop: still mentions"] += 1; continue
        if len(new.split()) < 0.5 * len(think.split()): st["drop: over half removed"] += 1; continue
        kept_frac.append(len(new.split()) / max(len(think.split()), 1))
        name = c["task_dir"].rsplit("/", 1)[0]
        t_ = ts.setdefault(name, load_taskset(name)).get(c["task"])
        text = "<think>\n" + new + "\n</think>" + content
        if score.score(c["task_dir"], content).get("reward") != 1.0: st["drop: answer fails"] += 1; continue
        rows.append({"prompt": task_messages(t_) + [{"role": "assistant", "content": text}], "task": c["task"],
                     "taskset": name, "completion_id": c["completion_id"], "source": "star-cleaned"})
        st["rows"] += 1
with open(out, "w") as fh:
    for r in rows: fh.write(json.dumps({"prompt": r["prompt"]}) + "\n")
json.dump([{k: v for k, v in r.items() if k != "prompt"} for r in rows], open(out + ".manifest.json", "w"), indent=1)
print(json.dumps({**st, "median_reasoning_kept": round(statistics.median(kept_frac), 3) if kept_frac else None}))
