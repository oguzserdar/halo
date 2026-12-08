Write a synthesizable Verilog module named `unit_c91c85`.

Ports:
- input        clk
- input        rst_n
- input        din
- output       q

Sequential circuit, rising edge of `clk`. `q` is a filtered copy of `din`: it only switches after the input has held the new value for 6 consecutive clock edges (the switching edge counts as the last of the 6; samples before the last reset do not count). `rst_n` (synchronous, active low) forces `q` to 0 and discards the samples seen so far.

Example (K = 6, starting right after a reset edge): `din` sampled on successive edges as 1 1 1 1 1 0 1 1 1 1 1 1 1 0 0 gives `q` after each of those edges = 0 0 0 0 0 0 0 0 0 0 0 1 1 1 1.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
