Write a synthesizable Verilog module named `cell_dfaf6b`.

Ports:
- input        clk
- input        rst_n
- input        din
- output       q

Behaviour: `din` is a noisy input sampled on every rising edge of `clk`. The registered output `q` changes to a value v only on a rising edge at which `din` has been sampled as v on 5 consecutive rising edges (this one included, all since the last reset) while `q` was not v; otherwise `q` keeps its value. Shorter runs (glitches) are ignored. `rst_n` is a synchronous reset, active low: on a rising edge where it is active, `q` becomes 0 and every sample taken before is forgotten.

Example (K = 5, starting right after a reset edge): `din` sampled on successive edges as 1 1 1 1 0 1 1 1 1 1 1 0 0 gives `q` after each of those edges = 0 0 0 0 0 0 0 0 0 1 1 1 1.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
