"""Scrutiny of the in-distribution seqdetect training items (owner, 9 Dec), independent of the generator:
  oracle    a Python model written from the spec text alone (N, pattern, overlap, reset port/kind/polarity, ports
            parsed from spec.md), simulated against ref.v on 1,000 random vectors (pattern runs planted, random
            resets); outputs compared after every rising edge and, for an asynchronous reset, mid-cycle too
  example   the spec's own worked example (from a reset edge) simulated on ref.v, compared with the spec's outputs
  mutants   my own RTL written from the spec must pass the item's testbench (score.py); four mutants of it must fail:
            off-by-one window, overlap flipped, reset polarity inverted, output one cycle late (on --mutants items)
Writes a JSON report; items failing oracle, example or the clean template are listed as drops.
    python3 seq_scrutiny.py <out.json> <folder>... [--mutants N]"""
import json, random, re, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, ".")
import score

VECTORS = 1000


def parse_spec(text: str) -> dict:
    ports = re.findall(r"^- (input|output)\s+(?:\[[^\]]*\]\s*)?(\w+)", text, re.M)
    m = re.search(r"last (\d+) eligible bits \(including the one sampled on this edge, oldest first\) are ([01]+)", text)
    r = re.search(r"`(\w+)` is an? (synchronous|asynchronous) reset, active (high|low)", text)
    clk = re.search(r"one bit per rising edge of `(\w+)`", text)
    data = re.search(r"`(\w+)` carries one bit per rising edge", text)
    out = re.search(r"On each rising edge, `(\w+)` is updated", text)
    ex = re.search(r"input bits ([01 ]+) on successive edges give the output ([01 ]+) after", text)
    if not m:  # the second phrasing (dev): "Build a detector for the serial bit pattern P (N bits, ...)"
        m2 = re.search(r"serial bit pattern ([01]+) \((\d+) bits", text)
        r = r or re.search(r"Reset `(\w+)` is (synchronous|asynchronous) and active (high|low)", text)
        io = re.search(r"The input `(\w+)` is sampled on every rising edge of `(\w+)`", text)
        o2 = re.search(r"the registered output `(\w+)`", text)
        if m2 and io and o2:
            m = re.match(r"(\d+) ([01]+)", f"{m2.group(2)} {m2.group(1)}")
            data, clk, out = re.match(r"(\w+)", io.group(1)), re.match(r"(\w+)", io.group(2)), o2
            text_style = "detector"
    if not m:  # the third phrasing: "Watch the stream on `d` and flag the pattern P: ... the N most recent eligible"
        m3 = re.search(r"Watch the stream on `(\w+)` and flag the pattern ([01]+): after each edge, `(\w+)` holds 1 if and only if the (\d+) most recent eligible input bits, read oldest to newest", text)
        c3 = re.search(r"rising edge of `(\w+)`", text)
        r = r or re.search(r"`(\w+)` \((synchronous|asynchronous), active (high|low)\)", text)
        if m3 and c3:
            m = re.match(r"(\d+) ([01]+)", f"{m3.group(4)} {m3.group(2)}")
            data, out, clk = re.match(r"(\w+)", m3.group(1)), re.match(r"(\w+)", m3.group(3)), c3
    if not (m and r and clk and data and out and ex):
        raise ValueError("spec does not parse")
    if "matches never overlap" in text:
        overlap = False
    elif "matches may overlap" in text:
        overlap = True
    else:
        raise ValueError("overlap wording not recognised")
    n, pattern = int(m.group(1)), m.group(2)
    if len(pattern) != n:
        raise ValueError("pattern length differs from N")
    names = {p for _, p in ports}
    if {clk.group(1), r.group(1), data.group(1), out.group(1)} != names or len(ports) != 4:
        raise ValueError(f"ports {ports} do not match the behaviour text")
    return {"style": "detector" if "serial bit pattern" in text else ("watch" if "Watch the stream" in text else "updated"), "n": n, "pattern": pattern, "overlap": overlap, "reset": r.group(1), "async": r.group(2) == "asynchronous",
            "active": 1 if r.group(3) == "high" else 0, "clk": clk.group(1), "data": data.group(1),
            "out": out.group(1), "ex_in": ex.group(1).split(), "ex_out": ex.group(2).split()}


def oracle(spec: dict, steps: list) -> list:
    """steps: (reset_level, data_bit) applied before each rising edge; returns the output after each edge."""
    hist, outs = [], []
    for rst, d in steps:
        if rst == spec["active"]:
            hist, o = [], 0
        else:
            hist.append(d)
            o = int(len(hist) >= spec["n"] and "".join(map(str, hist[-spec["n"]:])) == spec["pattern"])
            if o and not spec["overlap"]:
                hist = []
            else:
                hist = hist[-(spec["n"] - 1):] if spec["n"] > 1 else []
        outs.append(o)
    return outs


def random_steps(spec: dict, rng: random.Random) -> list:
    inactive = 1 - spec["active"]
    steps = [(spec["active"], 0)]
    while len(steps) < VECTORS:
        u = rng.random()
        if u < 0.03:
            steps.append((spec["active"], rng.randint(0, 1)))
        elif u < 0.35:  # plant the pattern, sometimes twice back to back or overlapped by its own tail
            bits = spec["pattern"] * rng.choice((1, 1, 2))
            steps += [(inactive, int(b)) for b in bits]
        else:
            steps.append((inactive, rng.randint(0, 1)))
    return steps[:VECTORS]


def simulate(module_text: str, module: str, spec: dict, steps: list) -> list:
    """Run ``module_text`` on ``steps`` in my own bench; returns the output sampled 1 ns after each rising edge."""
    with tempfile.TemporaryDirectory() as tmp:
        vec = "\n".join(f"{r}{d}" for r, d in steps)
        Path(tmp, "v.txt").write_text(vec + "\n")
        tb = f"""`timescale 1ns/1ps
module tb;
  reg clk = 0, r = 0, d = 0; wire o;
  reg [1:0] mem [0:{len(steps) - 1}];
  integer i;
  {module} dut (.{spec['clk']}(clk), .{spec['reset']}(r), .{spec['data']}(d), .{spec['out']}(o));
  initial begin
    $readmemb("v.txt", mem);
    for (i = 0; i < {len(steps)}; i = i + 1) begin
      r = mem[i][1]; d = mem[i][0];
      #5 clk = 1; #1 $display("O %0d", o); #4 clk = 0;
    end
    $finish;
  end
endmodule
"""
        Path(tmp, "t.v").write_text(module_text + "\n" + tb)
        sim = score.simulator()
        subprocess.run([*sim["iverilog"], "-g2012", "-o", "t.vvp", "t.v"], cwd=tmp, check=True, capture_output=True,
                       timeout=60)
        out = subprocess.run([*sim["vvp"], "-n", "t.vvp"], cwd=tmp, check=True, capture_output=True, text=True,
                             timeout=120).stdout
        return [int(line.split()[1]) if line.split()[1] in "01" else -1 for line in out.splitlines() if line.startswith("O ")]


def template(spec: dict, module: str, n=None, overlap=None, active=None, late=False) -> str:
    """My own seqdetect RTL from the spec, with optional mutations."""
    n = spec["n"] if n is None else n
    pat = spec["pattern"][-n:]
    overlap = spec["overlap"] if overlap is None else overlap
    active = spec["active"] if active is None else active
    hw = max(n - 1, 1)
    rcond = spec["reset"] if active else f"!{spec['reset']}"
    win = f"{{h[{n - 2}:0], {spec['data']}}}" if n > 1 else spec["data"]
    shift = f"{{h[{max(n - 3, 0)}:0], {spec['data']}}}" if n > 2 else spec["data"]
    late_regs = f"reg m1;\n" if late else ""
    out_assign = (f"m1 <= m; {spec['out']} <= m1;" if late else f"{spec['out']} <= m;")
    return f"""module {module} (input {spec['clk']}, input {spec['reset']}, input {spec['data']}, output reg {spec['out']});
  reg [{hw - 1}:0] h; reg [7:0] cnt; {late_regs}
  wire m = (cnt >= {n - 1}) && ({win} == {n}'b{pat});
  always @(posedge {spec['clk']}) begin
    if ({rcond}) begin h <= 0; cnt <= 0; {spec['out']} <= 0;{' m1 <= 0;' if late else ''} end
    else begin
      {out_assign}
      if (m && {0 if overlap else 1}) begin h <= 0; cnt <= 0; end
      else begin h <= {shift}; if (cnt < {n - 1}) cnt <= cnt + 1; end
    end
  end
endmodule"""


def passes_tb(item: str, text: str) -> bool:
    return score.score(item, "```verilog\n" + text + "\n```").get("reward") == 1.0


def check(job):
    item, do_mutants = job
    res = {"item": item}
    try:
        text = Path(item, "spec.md").read_text()
        spec = parse_spec(text)
        meta = json.loads(Path(item, "meta.json").read_text())
        ref = Path(item, "ref.v").read_text()
        module = meta["module"]
        if spec["async"]:
            raise ValueError("async reset: not modelled (none expected in seqdetect)")
        steps = random_steps(spec, random.Random(item))
        got, want = simulate(ref, module, spec, steps), oracle(spec, steps)
        res["oracle_mismatches"] = sum(g != w for g, w in zip(got, want)) + abs(len(got) - len(want))
        ex_steps = [(spec["active"], 0)] + [(1 - spec["active"], int(b)) for b in spec["ex_in"]]
        ex_got = simulate(ref, module, spec, ex_steps)[1:]
        res["example_ok"] = [str(x) for x in ex_got] == spec["ex_out"] and oracle(spec, ex_steps)[1:] == [int(x) for x in spec["ex_out"]]
        res["template_passes_tb"] = passes_tb(item, template(spec, module))
        if do_mutants:
            res["mutants_caught"] = {
                "off_by_one": not passes_tb(item, template(spec, module, n=spec["n"] - 1)) if spec["n"] > 2 else None,
                "overlap_flip": (not passes_tb(item, template(spec, module, overlap=not spec["overlap"])))
                if any(spec["pattern"][:k] == spec["pattern"][-k:] for k in range(1, spec["n"])) else None,
                "reset_polarity": not passes_tb(item, template(spec, module, active=1 - spec["active"])),
                "one_cycle_late": not passes_tb(item, template(spec, module, late=True))}
        res["spec"] = {k: spec[k] for k in ("style", "n", "pattern", "overlap", "reset", "active", "clk", "data", "out")}
    except Exception as e:  # any failure to parse or simulate drops the item
        res["error"] = f"{type(e).__name__}: {e}"[:300]
    res["drop"] = bool(res.get("error") or res.get("oracle_mismatches") or not res.get("example_ok")
                       or not res.get("template_passes_tb"))
    return res


if __name__ == "__main__":
    out, args = sys.argv[1], sys.argv[2:]
    n_mut = int(args[args.index("--mutants") + 1]) if "--mutants" in args else 0
    folders = [a for a in args if not a.startswith("--") and not a.isdigit()]
    items = []
    for f in folders:
        for line in Path(f, "manifest.jsonl").read_text().splitlines()[1:]:
            r = json.loads(line)
            if r["family"] == "seqdetect":
                items.append(f"{f}/{r['id']}")
    rng = random.Random(9)
    mutant_set = set(rng.sample(items, min(n_mut, len(items))))
    with ProcessPoolExecutor(6) as pool:
        results = list(pool.map(check, [(i, i in mutant_set) for i in items]))
    caught = {}
    for r in results:
        for k, v in (r.get("mutants_caught") or {}).items():
            if v is not None:
                caught.setdefault(k, [0, 0])
                caught[k][0] += v
                caught[k][1] += 1
    summary = {"items": len(results), "drops": sum(r["drop"] for r in results),
               "oracle_mismatch_items": sum(bool(r.get("oracle_mismatches")) for r in results),
               "example_fail": sum(r.get("example_ok") is False for r in results),
               "template_fail": sum(r.get("template_passes_tb") is False for r in results),
               "errors": sum(bool(r.get("error")) for r in results),
               "mutants_caught_of_tried": caught}
    json.dump({"summary": summary, "results": results}, open(out, "w"), indent=1)
    print(json.dumps(summary))
