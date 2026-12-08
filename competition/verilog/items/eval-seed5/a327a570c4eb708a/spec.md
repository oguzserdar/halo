Write a synthesizable Verilog module named `engine_923edb`.

Ports:
- input        clk
- input        clr
- input        sig_in
- output       sig_out
- output       evt

Behaviour: `sig_in` is a noisy input sampled on every rising edge of `clk`. The registered output `sig_out` changes to a value v only on a rising edge at which `sig_in` has been sampled as v on 4 consecutive rising edges (this one included, all since the last reset) while `sig_out` was not v; otherwise `sig_out` keeps its value. Shorter runs (glitches) are ignored. A second registered output `evt` is updated on the same edges: it becomes 1 on an edge at which `sig_out` goes from 0 to 1 and 0 on every other edge, so it is high for one cycle, together with the new `sig_out`. `clr` is a synchronous reset, active high: on a rising edge where it is active, `sig_out` becomes 0 and `evt` to 0 and every sample taken before is forgotten.

Example (K = 4, starting right after a reset edge): `sig_in` sampled on successive edges as 1 1 1 0 1 1 1 1 1 0 0 gives `sig_out` after each of those edges = 0 0 0 0 0 0 0 1 1 1 1 and `evt` = 0 0 0 0 0 0 0 1 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
