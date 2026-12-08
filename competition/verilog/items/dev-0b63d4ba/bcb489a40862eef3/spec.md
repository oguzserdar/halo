Write a synthesizable Verilog module named `path_919c92`.

Ports:
- input        clk
- input        reset
- input        raw
- output       clean
- output       changed

Sequential circuit, rising edge of `clk`. `clean` is a filtered copy of `raw`: it only switches after the input has held the new value for 7 consecutive clock edges (the switching edge counts as the last of the 7; samples before the last reset do not count). A second registered output `changed` is updated on the same edges: it becomes 1 on an edge at which `clean` goes from 1 to 0 and 0 on every other edge, so it is high for one cycle, together with the new `clean`. `reset` (synchronous, active high) forces `clean` to 1 and `changed` to 0 and discards the samples seen so far.

Example (K = 7, starting right after a reset edge): `raw` sampled on successive edges as 0 0 0 0 0 0 1 0 0 0 0 0 0 0 0 1 1 gives `clean` after each of those edges = 1 1 1 1 1 1 1 1 1 1 1 1 1 0 0 0 0 and `changed` = 0 0 0 0 0 0 0 0 0 0 0 0 0 1 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
