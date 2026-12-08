Write a synthesizable Verilog module named `stage_5ac5fd`.

Ports:
- input        clk
- input        rst
- input        din
- output       q
- output       edge_pulse

Behaviour: `din` is a noisy input sampled on every rising edge of `clk`. The registered output `q` changes to a value v only on a rising edge at which `din` has been sampled as v on 8 consecutive rising edges (this one included, all since the last reset) while `q` was not v; otherwise `q` keeps its value. Shorter runs (glitches) are ignored. A second registered output `edge_pulse` is updated on the same edges: it becomes 1 on an edge at which `q` changes value (in either direction) and 0 on every other edge, so it is high for one cycle, together with the new `q`. `rst` is a synchronous reset, active high: on a rising edge where it is active, `q` becomes 1 and `edge_pulse` to 0 and every sample taken before is forgotten.

Example (K = 8, starting right after a reset edge): `din` sampled on successive edges as 0 0 0 0 0 0 0 1 0 0 0 0 0 0 0 0 0 1 1 gives `q` after each of those edges = 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 0 0 0 0 and `edge_pulse` = 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
