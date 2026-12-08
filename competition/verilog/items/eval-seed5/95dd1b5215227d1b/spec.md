Write a synthesizable Verilog module named `engine_756775`.

Ports:
- input        clk
- input        clr_n
- input        bit_in
- output       match

Sequential circuit, rising edge of `clk`. Watch the stream on `bit_in` and flag the pattern 0011011: after each edge, `match` holds 1 if and only if the 7 most recent eligible input bits, read oldest to newest, spell 0011011. Only bits received after the last reset and after the last match are eligible: once a match is reported, the bits that formed it are discarded, so matches never overlap. `clr_n` (synchronous, active low) clears the output and makes every earlier bit ineligible. Example, starting right after a reset edge: input bits 0 0 1 1 0 1 1 0 0 1 1 0 1 1 0 0 1 1 0 1 1 on successive edges give the output 0 0 0 0 0 0 1 0 0 0 0 0 0 1 0 0 0 0 0 0 1 after each of those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
