Write a synthesizable Verilog module named `engine_594dc6`.

Ports:
- input        clk
- input        clr_n
- input        sig_in
- output       sig_out
- output       evt

Behaviour: `sig_in` is a noisy input sampled on every rising edge of `clk`. The registered output `sig_out` changes to a value v only on a rising edge at which `sig_in` has been sampled as v on 7 consecutive rising edges (this one included, all since the last reset) while `sig_out` was not v; otherwise `sig_out` keeps its value. Shorter runs (glitches) are ignored. A second registered output `evt` is updated on the same edges: it becomes 1 on an edge at which `sig_out` goes from 1 to 0 and 0 on every other edge, so it is high for one cycle, together with the new `sig_out`. `clr_n` is a synchronous reset, active low: on a rising edge where it is active, `sig_out` becomes 1 and `evt` to 0 and every sample taken before is forgotten.

Example (K = 7, starting right after a reset edge): `sig_in` sampled on successive edges as 0 0 0 0 0 0 1 0 0 0 0 0 0 0 0 1 1 gives `sig_out` after each of those edges = 1 1 1 1 1 1 1 1 1 1 1 1 1 0 0 0 0 and `evt` = 0 0 0 0 0 0 0 0 0 0 0 0 0 1 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
