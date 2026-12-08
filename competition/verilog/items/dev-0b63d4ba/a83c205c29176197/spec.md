Write a synthesizable Verilog module named `engine_369a1a`.

Ports:
- input        clk
- input        clr_n
- input        sig_in
- output       sig_out

Sequential circuit, rising edge of `clk`. `sig_out` is a filtered copy of `sig_in`: it only switches after the input has held the new value for 8 consecutive clock edges (the switching edge counts as the last of the 8; samples before the last reset do not count). `clr_n` (synchronous, active low) forces `sig_out` to 1 and discards the samples seen so far.

Example (K = 8, starting right after a reset edge): `sig_in` sampled on successive edges as 0 0 0 0 0 0 0 1 0 0 0 0 0 0 0 0 0 1 1 gives `sig_out` after each of those edges = 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 0 0 0 0.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
