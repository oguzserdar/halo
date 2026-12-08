Write a synthesizable Verilog module named `engine_1d7037`.

Ports:
- input        clk
- input        reset_n
- input        raw
- output       clean
- output       changed

Build a 3-sample debouncer. On each rising edge of `clk` the circuit samples `raw`. Output `clean` (a register) takes the sampled value v at the edge where the last 3 samples since reset, including the current one, are all equal to v; at every other edge it holds. A second registered output `changed` is updated on the same edges: it becomes 1 on an edge at which `clean` goes from 0 to 1 and 0 on every other edge, so it is high for one cycle, together with the new `clean`. Reset `reset_n` is synchronous and active low; it sets `clean` to 0 and `changed` to 0 and clears the sample history, so after reset a change needs 3 fresh samples.

Example (K = 3, starting right after a reset edge): `raw` sampled on successive edges as 1 1 0 1 1 1 1 0 0 gives `clean` after each of those edges = 0 0 0 0 0 1 1 1 1 and `changed` = 0 0 0 0 0 1 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
