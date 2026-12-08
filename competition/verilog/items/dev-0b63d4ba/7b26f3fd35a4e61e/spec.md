Write a synthesizable Verilog module named `path_e72030`.

Ports:
- input        clk
- input        rst_n
- input        din
- output       q
- output       edge_pulse

Build a 8-sample debouncer. On each rising edge of `clk` the circuit samples `din`. Output `q` (a register) takes the sampled value v at the edge where the last 8 samples since reset, including the current one, are all equal to v; at every other edge it holds. A second registered output `edge_pulse` is updated on the same edges: it becomes 1 on an edge at which `q` changes value (in either direction) and 0 on every other edge, so it is high for one cycle, together with the new `q`. Reset `rst_n` is synchronous and active low; it sets `q` to 0 and `edge_pulse` to 0 and clears the sample history, so after reset a change needs 8 fresh samples.

Example (K = 8, starting right after a reset edge): `din` sampled on successive edges as 1 1 1 1 1 1 1 0 1 1 1 1 1 1 1 1 1 0 0 gives `q` after each of those edges = 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1 1 1 1 and `edge_pulse` = 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
