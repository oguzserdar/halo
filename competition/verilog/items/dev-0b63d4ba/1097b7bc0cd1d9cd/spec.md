Write a synthesizable Verilog module named `block_3bf6d5`.

Ports:
- input        clk
- input        clr
- input        sig_in
- output       sig_out
- output       evt

Build a 4-sample debouncer. On each rising edge of `clk` the circuit samples `sig_in`. Output `sig_out` (a register) takes the sampled value v at the edge where the last 4 samples since reset, including the current one, are all equal to v; at every other edge it holds. A second registered output `evt` is updated on the same edges: it becomes 1 on an edge at which `sig_out` goes from 0 to 1 and 0 on every other edge, so it is high for one cycle, together with the new `sig_out`. Reset `clr` is synchronous and active high; it sets `sig_out` to 1 and `evt` to 0 and clears the sample history, so after reset a change needs 4 fresh samples.

Example (K = 4, starting right after a reset edge): `sig_in` sampled on successive edges as 0 0 0 1 0 0 0 0 0 1 1 gives `sig_out` after each of those edges = 1 1 1 1 1 1 1 0 0 0 0 and `evt` = 0 0 0 0 0 0 0 0 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
