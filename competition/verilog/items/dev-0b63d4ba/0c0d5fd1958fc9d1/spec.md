Write a synthesizable Verilog module named `block_f42376`.

Ports:
- input        clk
- input        rst
- input        din
- output       q

Sequential circuit, rising edge of `clk`. `q` is a filtered copy of `din`: it only switches after the input has held the new value for 3 consecutive clock edges (the switching edge counts as the last of the 3; samples before the last reset do not count). `rst` (synchronous, active high) forces `q` to 1 and discards the samples seen so far.

Example (K = 3, starting right after a reset edge): `din` sampled on successive edges as 0 0 1 0 0 0 0 1 1 gives `q` after each of those edges = 1 1 1 1 1 0 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
