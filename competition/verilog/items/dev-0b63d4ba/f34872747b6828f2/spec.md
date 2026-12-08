Write a synthesizable Verilog module named `stage_87d642`.

Ports:
- input        clk
- input        reset_n
- input        din
- output       found

Sequential circuit, rising edge of `clk`. Watch the stream on `din` and flag the pattern 000000: after each edge, `found` holds 1 if and only if the 6 most recent eligible input bits, read oldest to newest, spell 000000. Every bit received since the last reset is eligible, so matches may overlap: the tail of one match can start the next. `reset_n` (synchronous, active low) clears the output and makes every earlier bit ineligible. Example, starting right after a reset edge: input bits 0 0 0 0 0 0 0 0 0 0 0 0 0 on successive edges give the output 0 0 0 0 0 1 1 1 1 1 1 1 1 after each of those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
