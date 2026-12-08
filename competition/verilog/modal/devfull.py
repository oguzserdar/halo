"""Full dev set (213) on Nebius Lightning, thinking on, 1 pass. Compare to Modal base 102/105/105. Key never printed."""
import json, os, sys, collections, urllib.request, concurrent.futures as cf
V = os.getcwd(); sys.path.insert(0, V)
import score
from prompts import task_messages
key = next(l.split("=",1)[1].strip().strip('"\'') for l in open(os.path.expanduser("~/Documents/halo-entry/halo-private/.env")) if l.startswith("NEBIUS_API_KEY="))
D = "items/dev-0b63d4ba"
tasks = sorted(t for t in os.listdir(D) if os.path.isdir(f"{D}/{t}"))
out = open("/tmp/nebprobe/devfull.jsonl", "a")
def ask(t):
    body = {"model": "nvidia/Nemotron-3_5-Lightning", "messages": task_messages(f"{D}/{t}"), "temperature": 1.0, "top_p": 0.95,
            "max_tokens": 32768, "chat_template_kwargs": {"enable_thinking": True}}
    req = urllib.request.Request("https://api.tokenfactory.nebius.com/v1/chat/completions", data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    for attempt in range(3):
        try:
            d = json.load(urllib.request.urlopen(req, timeout=1200)); break
        except Exception as e:
            err = str(e)[:150]
    else:
        return t, None, "error:" + err, 0
    c = d["choices"][0]; content = c["message"].get("content") or ""
    ok = bool(content) and score.score(f"{D}/{t}", content).get("reward") == 1.0
    return t, ok, c.get("finish_reason"), d.get("usage", {}).get("completion_tokens", 0)
fam = collections.defaultdict(lambda: [0, 0]); n = ok_n = lengths = toks = errs = 0
with cf.ThreadPoolExecutor(30) as ex:
    for t, ok, fin, ct in ex.map(ask, tasks):
        out.write(json.dumps({"task": t, "ok": ok, "finish": fin, "tokens": ct}) + "\n"); out.flush()
        f = json.load(open(f"{D}/{t}/meta.json"))["family"]; fam[f][1] += 1
        if ok is None: errs += 1; continue
        n += 1; ok_n += ok; fam[f][0] += ok; lengths += fin == "length"; toks += ct
print(f"NEBIUS dev: {ok_n}/{len(tasks)} pass ({errs} errors), cut at 32k: {lengths}, tokens {toks}, cost ${toks*0.24/1e6:.2f}")
print("MODAL base dev for comparison: 102 / 105 / 105 (3 seeds), mean 104.0")
for f, (a, b) in sorted(fam.items()): print(f"  {f:10} {a}/{b}")
