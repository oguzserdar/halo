Write a synthesizable Verilog module named `block_b5f445`.

Ports:
- input        clk
- input        reset
- input        din
- output       found

Sequential circuit, rising edge of `clk`. Watch the stream on `din` and flag the pattern 0000000: after each edge, `found` holds 1 if and only if the 7 most recent eligible input bits, read oldest to newest, spell 0000000. Every bit received since the last reset is eligible, so matches may overlap: the tail of one match can start the next. `reset` (synchronous, active high) clears the output and makes every earlier bit ineligible. Example, starting right after a reset edge: input bits 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 on successive edges give the output 0 0 0 0 0 0 1 1 1 1 1 1 1 1 1 after each of those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
