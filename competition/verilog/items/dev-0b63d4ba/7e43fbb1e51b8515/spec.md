Write a synthesizable Verilog module named `block_70f28b`.

Ports:
- input        clk
- input        reset_n
- input        raw
- output       clean
- output       changed

Behaviour: `raw` is a noisy input sampled on every rising edge of `clk`. The registered output `clean` changes to a value v only on a rising edge at which `raw` has been sampled as v on 6 consecutive rising edges (this one included, all since the last reset) while `clean` was not v; otherwise `clean` keeps its value. Shorter runs (glitches) are ignored. A second registered output `changed` is updated on the same edges: it becomes 1 on an edge at which `clean` changes value (in either direction) and 0 on every other edge, so it is high for one cycle, together with the new `clean`. `reset_n` is a synchronous reset, active low: on a rising edge where it is active, `clean` becomes 0 and `changed` to 0 and every sample taken before is forgotten.

Example (K = 6, starting right after a reset edge): `raw` sampled on successive edges as 1 1 1 1 1 0 1 1 1 1 1 1 1 0 0 gives `clean` after each of those edges = 0 0 0 0 0 0 0 0 0 0 0 1 1 1 1 and `changed` = 0 0 0 0 0 0 0 0 0 0 0 1 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
