Write a synthesizable Verilog module named `block_7f0a3e`.

Ports:
- input        clk
- input        reset_n
- input        raw
- output       clean

Sequential circuit, rising edge of `clk`. `clean` is a filtered copy of `raw`: it only switches after the input has held the new value for 7 consecutive clock edges (the switching edge counts as the last of the 7; samples before the last reset do not count). `reset_n` (synchronous, active low) forces `clean` to 1 and discards the samples seen so far.

Example (K = 7, starting right after a reset edge): `raw` sampled on successive edges as 0 0 0 0 0 0 1 0 0 0 0 0 0 0 0 1 1 gives `clean` after each of those edges = 1 1 1 1 1 1 1 1 1 1 1 1 1 0 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
