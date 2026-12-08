Write a synthesizable Verilog module named `path_129d6a`.

Ports:
- input        clk
- input        rst
- input        din
- output       q
- output       edge_pulse

Sequential circuit, rising edge of `clk`. `q` is a filtered copy of `din`: it only switches after the input has held the new value for 8 consecutive clock edges (the switching edge counts as the last of the 8; samples before the last reset do not count). A second registered output `edge_pulse` is updated on the same edges: it becomes 1 on an edge at which `q` goes from 0 to 1 and 0 on every other edge, so it is high for one cycle, together with the new `q`. `rst` (synchronous, active high) forces `q` to 0 and `edge_pulse` to 0 and discards the samples seen so far.

Example (K = 8, starting right after a reset edge): `din` sampled on successive edges as 1 1 1 1 1 1 1 0 1 1 1 1 1 1 1 1 1 0 0 gives `q` after each of those edges = 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1 1 1 1 and `edge_pulse` = 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
