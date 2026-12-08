Write a synthesizable Verilog module named `core_b89873`.

Ports:
- input        clk
- input        clr
- input        sig_in
- output       sig_out

Behaviour: `sig_in` is a noisy input sampled on every rising edge of `clk`. The registered output `sig_out` changes to a value v only on a rising edge at which `sig_in` has been sampled as v on 8 consecutive rising edges (this one included, all since the last reset) while `sig_out` was not v; otherwise `sig_out` keeps its value. Shorter runs (glitches) are ignored. `clr` is a synchronous reset, active high: on a rising edge where it is active, `sig_out` becomes 1 and every sample taken before is forgotten.

Example (K = 8, starting right after a reset edge): `sig_in` sampled on successive edges as 0 0 0 0 0 0 0 1 0 0 0 0 0 0 0 0 0 1 1 gives `sig_out` after each of those edges = 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 0 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
