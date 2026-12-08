Write a synthesizable Verilog module named `stage_e890e2`.

Ports:
- input        clk
- input        rst
- input        x
- output       hit

Sequential circuit, rising edge of `clk`. Watch the stream on `x` and flag the pattern 0110100: after each edge, `hit` holds 1 if and only if the 7 most recent eligible input bits, read oldest to newest, spell 0110100. Every bit received since the last reset is eligible, so matches may overlap: the tail of one match can start the next. `rst` (synchronous, active high) clears the output and makes every earlier bit ineligible. Example, starting right after a reset edge: input bits 0 1 1 0 1 0 0 1 1 0 1 0 0 0 1 1 0 1 0 0 on successive edges give the output 0 0 0 0 0 0 1 0 0 0 0 0 1 0 0 0 0 0 0 1 after each of those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
