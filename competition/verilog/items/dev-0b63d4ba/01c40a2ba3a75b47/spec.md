Write a synthesizable Verilog module named `block_a33074`.

Ports:
- input        clk
- input        rst_n
- input        din
- output       q
- output       edge_pulse

Sequential circuit, rising edge of `clk`. `q` is a filtered copy of `din`: it only switches after the input has held the new value for 4 consecutive clock edges (the switching edge counts as the last of the 4; samples before the last reset do not count). A second registered output `edge_pulse` is updated on the same edges: it becomes 1 on an edge at which `q` changes value (in either direction) and 0 on every other edge, so it is high for one cycle, together with the new `q`. `rst_n` (synchronous, active low) forces `q` to 1 and `edge_pulse` to 0 and discards the samples seen so far.

Example (K = 4, starting right after a reset edge): `din` sampled on successive edges as 0 0 0 1 0 0 0 0 0 1 1 gives `q` after each of those edges = 1 1 1 1 1 1 1 0 0 0 0 and `edge_pulse` = 0 0 0 0 0 0 0 1 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
