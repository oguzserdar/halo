"""Estimate a LoRA SFT run's cost on modal_G (2 x H200) from its built rows, scaled from the first SFT run's
measured run, to choose its cap. An estimate, not a worst case: the cap is what modal_G enforces.

    python3 sft_quote.py <lightning_sft.jsonl> --passes 2

The config trains one unpacked row per micro-step (packing false, batch 1), so training time grows with the rows'
length. Measured on run 20261205-023644-516a25: 1,762 rows of 3,258,858 characters (each row's prompt messages as
JSON), 2 passes, train_runtime 732.7 s; the launcher's own bound for the whole run was $2.98, i.e. 943 s at
modal_G's rate, so 210 s outside training (image, gate, load, merged save). The estimate is that overhead plus the
rows' characters x passes at the measured characters per second, times MARGIN, at modal_G's rate, rounded up.
v1's rows were short (about 1,850 characters); thinking-on rows run to 32,768 tokens, unpacked at batch 1, and may train
slower per character (attention grows faster than the row): NOT MEASURED. The quote therefore also gives the estimate
at LONG_ROW_MARGIN, the suggested cap for such rows.
"""

import argparse
import json
import math
from decimal import ROUND_CEILING, Decimal
from pathlib import Path

MEASURED_CHARS, MEASURED_TRAIN_S, MEASURED_PASSES = 3_258_858, 732.7, 2
CHARS_PER_S = MEASURED_CHARS * MEASURED_PASSES / MEASURED_TRAIN_S
OVERHEAD_S = 210
MARGIN = 1.25
LONG_ROW_MARGIN = 2.0  # thinking-on rows: unmeasured per-character speed on long rows
# modal_G at G_GPUS=2: 2 x H200 $0.001386/s, 8 cores $0.0000131/s, 128 GiB $0.00000222/s (modal.com/pricing, 5 Dec)
DOLLARS_PER_SECOND = 2 * 0.001386 + 8 * 0.0000131 + 128 * 0.00000222
FLOOR_USD = Decimal("2.98")  # the first run's bound: a run on those rows plus more costs at least about this


def row_chars(path: Path) -> int:
    return sum(len(json.dumps(json.loads(line)["prompt"], ensure_ascii=False)) for line in path.open() if line.strip())


# Owner, 6 Dec (option B): the big run's cap is 2x the measured rate. Measured = the largest ratio of a finished
# thinking-on SFT run's billed upper bound to its plain estimate (estimate() at MARGIN): v3full 5.03 / 14.87 = 0.338,
# v3gptoss 4.34 / 18.95 = 0.229 (G-results/<stamp>/spend.json and the plans' estimate_usd).
MEASURED_BOUND_RATIO = Decimal("0.338")
MEASURED_CAP_FACTOR = Decimal("2")


def measured_cap(chars: int, passes: int) -> Decimal:
    """The option-B cap: MEASURED_CAP_FACTOR x MEASURED_BOUND_RATIO x the plain estimate, rounded up to the cent."""
    plain = estimate(chars, passes)[1]
    return (plain * MEASURED_BOUND_RATIO * MEASURED_CAP_FACTOR).quantize(Decimal("0.01"), rounding=ROUND_CEILING)


def estimate(chars: int, passes: int, margin: float = MARGIN) -> tuple[float, Decimal]:
    """(seconds, dollars) estimated for rows of ``chars`` characters trained ``passes`` times, with ``margin``."""
    seconds = (OVERHEAD_S + chars * passes / CHARS_PER_S) * margin
    return seconds, Decimal(math.ceil(seconds * DOLLARS_PER_SECOND * 100)) / 100


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rows", type=Path)
    ap.add_argument("--passes", type=int, choices=(2, 3))
    ap.add_argument("--measured", action="store_true",
                    help="the v5 quote: one epoch at measured_cap (2 x the measured rate), the figure the owner approves")
    a = ap.parse_args(argv)
    if a.measured == (a.passes is not None):
        raise SystemExit("give --passes 2|3, or --measured (one epoch) alone")
    chars = row_chars(a.rows)
    if a.measured:
        print(json.dumps({"rows_chars": chars, "epochs": 1, "plain_estimate_usd": str(estimate(chars, 1)[1]),
                          "measured_cap_usd": str(measured_cap(chars, 1)),
                          "rule": f"ceil-to-cent({MEASURED_CAP_FACTOR} x {MEASURED_BOUND_RATIO} x plain estimate)"},
                         indent=1))
        return
    lengths = [len(json.dumps(json.loads(line)["prompt"], ensure_ascii=False)) for line in a.rows.open() if line.strip()]
    seconds, usd = estimate(chars, a.passes)
    long_seconds, long_usd = estimate(chars, a.passes, LONG_ROW_MARGIN)
    print(json.dumps({"rows": len(lengths), "rows_chars": chars, "longest_row_chars": max(lengths, default=0),
                      "passes": a.passes, "estimate_minutes": round(seconds / 60, 1), "estimate_usd": str(usd),
                      "long_rows_minutes": round(long_seconds / 60, 1), "long_rows_usd": str(long_usd),
                      "note": f"estimate with a {MARGIN} margin, not a worst case; long_rows at {LONG_ROW_MARGIN} is the "
                              "suggested cap for thinking-on rows (their per-character speed is not measured)"},
                     indent=1))


if __name__ == "__main__":
    main()
