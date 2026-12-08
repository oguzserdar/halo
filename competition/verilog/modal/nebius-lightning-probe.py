"""Nebius vs Modal probe for Nemotron-3.5-Lightning, thinking on. Cost cap ~$0.20. Key never printed."""
import json, os, sys, random, collections, urllib.request, concurrent.futures as cf, time
V = os.getcwd(); sys.path.insert(0, V)
import score
from prompts import task_messages
key = next(l.split("=",1)[1].strip().strip('"\'') for l in open(os.path.expanduser("~/Documents/halo-entry/halo-private/.env")) if l.startswith("NEBIUS_API_KEY="))
MODEL = "nvidia/Nemotron-3_5-Lightning"
stepf = collections.defaultdict(list)
for l in open("data/train/base-think-full600/base_think_full600.jsonl"):
    r = json.loads(l); stepf[r["task"]].append(r)
fam = {t: json.load(open(f"items/train-seed1/{t}/meta.json"))["family"] for t in stepf}
want = ["traffic","traffic","vending","handshake","counter","lfsr","crcstep","compare","shiftreg","satarith"]
random.seed(7); chosen = []
for f in want:
    pool = [t for t in stepf if fam[t] == f and t not in chosen]; chosen.append(random.choice(pool))
def modal_pass(t):
    return sum(score.score(r["task_dir"], (r["message"] or {}).get("content") or "").get("reward") == 1.0 for r in stepf[t])
def ask(t, i):
    body = {"model": MODEL, "messages": task_messages(f"items/train-seed1/{t}"), "temperature": 1.0, "top_p": 0.95,
            "max_tokens": 32768, "chat_template_kwargs": {"enable_thinking": True}, "seed": 9000 + i}
    req = urllib.request.Request("https://api.tokenfactory.nebius.com/v1/chat/completions", data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    t0 = time.time()
    try:
        d = json.load(urllib.request.urlopen(req, timeout=900))
    except Exception as e:
        return t, i, None, str(e)[:200], 0, 0, time.time() - t0
    m = d["choices"][0]["message"]; u = d.get("usage", {})
    content = m.get("content") or ""
    reasoning = m.get("reasoning_content") or m.get("reasoning") or ""
    ok = bool(content) and score.score(f"items/train-seed1/{t}", content).get("reward") == 1.0
    return t, i, ok, d["choices"][0].get("finish_reason"), u.get("completion_tokens", 0), len(reasoning), time.time() - t0
jobs = [(t, i) for t in chosen for i in range(2)]
res = collections.defaultdict(list); toks = 0
with cf.ThreadPoolExecutor(10) as ex:
    for t, i, ok, fin, ct, rlen, dt in ex.map(lambda a: ask(*a), jobs):
        res[t].append((ok, fin, ct, rlen, round(dt))); toks += ct
print(f"{'family':10} {'task':17} modal(of4) nebius(of2) details[ok,finish,completion_tokens,reasoning_chars,secs]")
mt = nt = 0
for t in chosen:
    mp = modal_pass(t); np_ = sum(1 for r in res[t] if r[0]); mt += mp; nt += np_
    print(f"{fam[t]:10} {t:17} {mp}/4        {np_}/2        {res[t]}")
print(f"modal {mt}/40 = {mt/40:.0%}   nebius {nt}/20 = {nt/20:.0%}   completion tokens {toks}  est cost ${toks*0.24/1e6:.3f}")
