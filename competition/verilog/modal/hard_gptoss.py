"""gpt-oss-120b (Apache-2.0, open weights) on the training questions Lightning never solved in step F (0/4). 1 answer each."""
import json, os, sys, statistics, collections, urllib.request, concurrent.futures as cf
V = os.getcwd(); sys.path.insert(0, V)
import score
from prompts import task_messages
key = next(l.split("=",1)[1].strip().strip('"\'') for l in open(os.path.expanduser("~/Documents/halo-entry/halo-private/.env")) if l.startswith("NEBIUS_API_KEY="))
stepf = collections.defaultdict(list)
for l in open("data/train/base-think-full600/base_think_full600.jsonl"):
    r = json.loads(l); stepf[r["task"]].append(r)
def passes(t): return sum(score.score(r["task_dir"], (r["message"] or {}).get("content") or "").get("reward") == 1.0 for r in stepf[t])
with cf.ThreadPoolExecutor(8) as ex: pc = dict(zip(stepf, ex.map(passes, stepf)))
zero = sorted(t for t, p in pc.items() if p == 0)
fam = {t: json.load(open(f"items/train-seed1/{t}/meta.json"))["family"] for t in zero}
def ask(t):
    body = {"model": "openai/gpt-oss-120b", "messages": task_messages(f"items/train-seed1/{t}"), "temperature": 1.0, "top_p": 0.95,
            "max_tokens": 32768, "reasoning_effort": "high"}
    req = urllib.request.Request("https://api.tokenfactory.nebius.com/v1/chat/completions", data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try: d = json.load(urllib.request.urlopen(req, timeout=1200))
    except Exception as e: return t, None, 0, 0
    m = d["choices"][0]["message"]; c = m.get("content") or ""
    ok = bool(c) and score.score(f"items/train-seed1/{t}", c).get("reward") == 1.0
    return t, ok, d.get("usage", {}).get("completion_tokens", 0), len(m.get("reasoning_content") or m.get("reasoning") or "")
fr = collections.defaultdict(lambda: [0, 0]); toks = 0; rl = []; errs = 0
with cf.ThreadPoolExecutor(30) as ex:
    for t, ok, ct, r in ex.map(ask, zero):
        if ok is None: errs += 1; continue
        fr[fam[t]][1] += 1; fr[fam[t]][0] += ok; toks += ct; rl.append(r)
tot = sum(a for a, b in fr.values()); n = sum(b for a, b in fr.values())
print(f"gpt-oss-120b on Lightning's {len(zero)} zero-pass training questions: {tot}/{n} solved, {errs} errors, median reasoning chars {statistics.median(rl) if rl else 0:.0f}, cost ${toks*0.6/1e6:.2f}")
for f, (a, b) in sorted(fr.items()): print(f"  {f:10} {a}/{b}")
