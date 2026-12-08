Write a synthesizable Verilog module named `logic_a7a557`.

Ports:
- input        clk
- input        clr_n
- input        sig_in
- output       sig_out
- output       evt

Build a 8-sample debouncer. On each rising edge of `clk` the circuit samples `sig_in`. Output `sig_out` (a register) takes the sampled value v at the edge where the last 8 samples since reset, including the current one, are all equal to v; at every other edge it holds. A second registered output `evt` is updated on the same edges: it becomes 1 on an edge at which `sig_out` goes from 1 to 0 and 0 on every other edge, so it is high for one cycle, together with the new `sig_out`. Reset `clr_n` is synchronous and active low; it sets `sig_out` to 1 and `evt` to 0 and clears the sample history, so after reset a change needs 8 fresh samples.

Example (K = 8, starting right after a reset edge): `sig_in` sampled on successive edges as 0 0 0 0 0 0 0 1 0 0 0 0 0 0 0 0 0 1 1 gives `sig_out` after each of those edges = 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 0 0 0 0 and `evt` = 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
