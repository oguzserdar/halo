Write a synthesizable Verilog module named `path_87a0d0`.

Ports:
- input        clk
- input        rst
- input        din
- output       q
- output       edge_pulse

Build a 2-sample debouncer. On each rising edge of `clk` the circuit samples `din`. Output `q` (a register) takes the sampled value v at the edge where the last 2 samples since reset, including the current one, are all equal to v; at every other edge it holds. A second registered output `edge_pulse` is updated on the same edges: it becomes 1 on an edge at which `q` goes from 0 to 1 and 0 on every other edge, so it is high for one cycle, together with the new `q`. Reset `rst` is synchronous and active high; it sets `q` to 1 and `edge_pulse` to 0 and clears the sample history, so after reset a change needs 2 fresh samples.

Example (K = 2, starting right after a reset edge): `din` sampled on successive edges as 0 1 0 0 0 1 1 gives `q` after each of those edges = 1 1 1 0 0 0 1 and `edge_pulse` = 0 0 0 0 0 0 1.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
