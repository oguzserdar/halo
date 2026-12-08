Write a synthesizable Verilog module named `path_03d429`.

Ports:
- input        clk
- input        reset
- input        raw
- output       clean

Sequential circuit, rising edge of `clk`. `clean` is a filtered copy of `raw`: it only switches after the input has held the new value for 2 consecutive clock edges (the switching edge counts as the last of the 2; samples before the last reset do not count). `reset` (synchronous, active high) forces `clean` to 0 and discards the samples seen so far.

Example (K = 2, starting right after a reset edge): `raw` sampled on successive edges as 1 0 1 1 1 0 0 gives `clean` after each of those edges = 0 0 0 1 1 1 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
