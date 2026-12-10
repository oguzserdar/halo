"""Item-level functional isolation of the in-distribution training folders (owner, 9 Dec) against dev and official:
funcdedupe's own behavioural layers with dev + official on its training side; every new item with a full or partial
behavioural match is dropped (funcdedupe.drop_items); then the survivors are compared again and, for each folder,
items-id/<folder>.funcdedupe.json records its digest and that no match remains. The operation layer is reported,
not acted on: same task types are allowed, same problems are not.   python3 fd_id.py items-id/train-ev ..."""
import json, sys
sys.path.insert(0, ".")
import funcdedupe as F
from tasksets import load_taskset
folders = sys.argv[1:]
train = F.load_set("items/dev-0b63d4ba") + F.load_set("items/eval-seed5")

def pass_once():
    evals = [d for f in folders for d in F.load_set(f)]
    layers = F.run_layers(evals, train, 6)
    caught = F.flagged(layers)
    behav = set().union(*(caught[l] for l in F.BEHAVIOURAL)) | caught["partial"]
    return evals, layers, caught, behav

evals, layers, caught, behav = pass_once()
first = {"eval_designs": len(evals), "dropped": len(behav), **{f"{l}_full": len(caught[l]) for l in F.BEHAVIOURAL},
         "partial_only": len(caught["partial"]), "incomplete_searches": len(layers["incomplete_searches"])}
print("first pass", json.dumps(first))
if behav:
    F.drop_items(folders, {n: "functional match with dev/official" for n in behav}, 1, True)
    evals, layers, caught, behav = pass_once()
second = {"eval_designs": len(evals), "remaining_matches": len(behav), "operation_matches": len(caught["operation"]),
          "incomplete_searches": len(layers["incomplete_searches"]), "undecided": layers["coverage"].get("undecided")}
print("second pass", json.dumps(second))
for f in folders:
    ts = load_taskset(f)
    json.dump({"set": f, "digest": ts.digest, "items": len(ts.ids), "against": ["items/dev-0b63d4ba", "items/eval-seed5"],
               "first_pass": first, "second_pass": second, "dropped": sorted(n for n in behav if n.startswith(f + "/")),
               "passed": second["remaining_matches"] == 0 and second["incomplete_searches"] == 0},
              open(f"{f}.funcdedupe.json", "w"), indent=1)
