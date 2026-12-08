Write a synthesizable Verilog module named `engine_c470a1`.

Ports:
- input        clk
- input        reset_n
- input        din
- output       found

Sequential circuit, rising edge of `clk`. Watch the stream on `din` and flag the pattern 111011: after each edge, `found` holds 1 if and only if the 6 most recent eligible input bits, read oldest to newest, spell 111011. Every bit received since the last reset is eligible, so matches may overlap: the tail of one match can start the next. `reset_n` (synchronous, active low) clears the output and makes every earlier bit ineligible. Example, starting right after a reset edge: input bits 1 1 1 0 1 1 1 0 1 1 1 1 1 0 1 1 on successive edges give the output 0 0 0 0 0 1 0 0 0 1 0 0 0 0 0 1 after each of those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
