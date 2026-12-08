Write a synthesizable Verilog module named `engine_57b5a6`.

Ports:
- input        clk
- input        reset
- input        raw
- output       clean

Build a 5-sample debouncer. On each rising edge of `clk` the circuit samples `raw`. Output `clean` (a register) takes the sampled value v at the edge where the last 5 samples since reset, including the current one, are all equal to v; at every other edge it holds. Reset `reset` is synchronous and active high; it sets `clean` to 1 and clears the sample history, so after reset a change needs 5 fresh samples.

Example (K = 5, starting right after a reset edge): `raw` sampled on successive edges as 0 0 0 0 1 0 0 0 0 0 0 1 1 gives `clean` after each of those edges = 1 1 1 1 1 1 1 1 1 0 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
