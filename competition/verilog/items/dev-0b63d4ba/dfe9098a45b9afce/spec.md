Write a synthesizable Verilog module named `core_524d64`.

Ports:
- input        clk
- input        clr
- input        sig_in
- output       sig_out

Build a 7-sample debouncer. On each rising edge of `clk` the circuit samples `sig_in`. Output `sig_out` (a register) takes the sampled value v at the edge where the last 7 samples since reset, including the current one, are all equal to v; at every other edge it holds. Reset `clr` is synchronous and active high; it sets `sig_out` to 0 and clears the sample history, so after reset a change needs 7 fresh samples.

Example (K = 7, starting right after a reset edge): `sig_in` sampled on successive edges as 1 1 1 1 1 1 0 1 1 1 1 1 1 1 1 0 0 gives `sig_out` after each of those edges = 0 0 0 0 0 0 0 0 0 0 0 0 0 1 1 1 1.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
