"""Teacher probe on Nebius: 40 random training questions x 1 answer per model, thinking on. Key never printed.
Reports pass rate, median reasoning length (chars), cost, cost per correct answer, vs Lightning's step F rate on the same 40."""
import json, os, sys, random, statistics, collections, urllib.request, concurrent.futures as cf
V = os.getcwd(); sys.path.insert(0, V)
import score
from prompts import task_messages
key = next(l.split("=",1)[1].strip().strip('"\'') for l in open(os.path.expanduser("~/Documents/halo-entry/halo-private/.env")) if l.startswith("NEBIUS_API_KEY="))
PRICE_OUT = {"nvidia/nemotron-3-super-120b-a12b": 0.9, "nvidia/Nemotron-3-Ultra-550b-a55b": 3.0, "openai/gpt-oss-120b": 0.6,
             "zai-org/GLM-5.3-Flash": 0.5, "deepseek-ai/DeepSeek-V4.1-Flash-1017": 1.2, "nvidia/Nemotron-3_5-Lightning": 0.24}
stepf = collections.defaultdict(list)
for l in open("data/train/base-think-full600/base_think_full600.jsonl"):
    r = json.loads(l); stepf[r["task"]].append(r)
random.seed(11); chosen = random.sample(sorted(stepf), 40)
light = sum(score.score(r["task_dir"], (r["message"] or {}).get("content") or "").get("reward") == 1.0 for t in chosen for r in stepf[t])
def ask(model, t):
    body = {"model": model, "messages": task_messages(f"items/train-seed1/{t}"), "temperature": 1.0, "top_p": 0.95, "max_tokens": 32768,
            "chat_template_kwargs": {"enable_thinking": True}}
    if "gpt-oss" in model: body["reasoning_effort"] = "high"
    req = urllib.request.Request("https://api.tokenfactory.nebius.com/v1/chat/completions", data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        d = json.load(urllib.request.urlopen(req, timeout=1200))
    except Exception as e:
        return model, t, None, 0, 0, str(e)[:120]
    m = d["choices"][0]["message"]; content = m.get("content") or ""
    reasoning = m.get("reasoning_content") or m.get("reasoning") or ""
    ok = bool(content) and score.score(f"items/train-seed1/{t}", content).get("reward") == 1.0
    return model, t, ok, d.get("usage", {}).get("completion_tokens", 0), len(reasoning), d["choices"][0].get("finish_reason")
jobs = [(m, t) for m in PRICE_OUT if "Lightning" not in m for t in chosen]
res = collections.defaultdict(list)
with cf.ThreadPoolExecutor(40) as ex:
    for model, t, ok, ct, rl, fin in ex.map(lambda a: ask(*a), jobs):
        res[model].append((ok, ct, rl, fin))
out = open("/tmp/nebprobe/teachers.txt", "w")
def p(s): print(s); out.write(s + "\n")
p(f"Same 40 random training questions. Lightning (our model) step F on Modal: {light}/160 = {light/160:.0%} (4 tries each)")
p(f"{'model':40} pass   errors  median_reasoning_chars  cut32k  cost    $/correct")
for model, rows in res.items():
    good = [r for r in rows if r[0] is not None]; ok = sum(1 for r in good if r[0]); errs = len(rows) - len(good)
    toks = sum(r[1] for r in good); cost = toks * PRICE_OUT[model] / 1e6
    med = statistics.median([r[2] for r in good]) if good else 0; cut = sum(1 for r in good if r[3] == "length")
    p(f"{model:40} {ok}/{len(good):<4} {errs:<7} {med:<22.0f} {cut:<7} ${cost:<6.2f} {('$%.4f' % (cost/ok)) if ok else '-'}")
