Write a synthesizable Verilog module named `engine_65eb58`.

Ports:
- input        clk
- input        rst_n
- input        x
- output       hit

Sequential circuit, rising edge of `clk`. Watch the stream on `x` and flag the pattern 0100001: after each edge, `hit` holds 1 if and only if the 7 most recent eligible input bits, read oldest to newest, spell 0100001. Only bits received after the last reset and after the last match are eligible: once a match is reported, the bits that formed it are discarded, so matches never overlap. `rst_n` (synchronous, active low) clears the output and makes every earlier bit ineligible. Example, starting right after a reset edge: input bits 0 1 0 0 0 0 1 0 0 0 0 1 0 1 0 0 0 0 1 on successive edges give the output 0 0 0 0 0 0 1 0 0 0 0 0 0 0 0 0 0 0 1 after each of those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
