Write a synthesizable Verilog module named `stage_10a4fe`.

Ports:
- input        clk
- input        reset
- input        raw
- output       clean
- output       changed

Behaviour: `raw` is a noisy input sampled on every rising edge of `clk`. The registered output `clean` changes to a value v only on a rising edge at which `raw` has been sampled as v on 7 consecutive rising edges (this one included, all since the last reset) while `clean` was not v; otherwise `clean` keeps its value. Shorter runs (glitches) are ignored. A second registered output `changed` is updated on the same edges: it becomes 1 on an edge at which `clean` goes from 0 to 1 and 0 on every other edge, so it is high for one cycle, together with the new `clean`. `reset` is a synchronous reset, active high: on a rising edge where it is active, `clean` becomes 1 and `changed` to 0 and every sample taken before is forgotten.

Example (K = 7, starting right after a reset edge): `raw` sampled on successive edges as 0 0 0 0 0 0 1 0 0 0 0 0 0 0 0 1 1 gives `clean` after each of those edges = 1 1 1 1 1 1 1 1 1 1 1 1 1 0 0 0 0 and `changed` = 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
