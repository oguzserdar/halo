Write a synthesizable Verilog module named `path_0e997e`.

Ports:
- input        clk
- input        rst_n
- input        x
- output       hit

Behaviour: `x` carries one bit per rising edge of `clk`. On each rising edge, `hit` is updated to 1 if the last 7 eligible bits (including the one sampled on this edge, oldest first) are 0001101, and to 0 otherwise. Only bits received after the last reset and after the last match are eligible: once a match is reported, the bits that formed it are discarded, so matches never overlap. `rst_n` is a synchronous reset, active low: on a rising edge where it is active, `hit` becomes 0 and every bit received before is forgotten. Example, starting right after a reset edge: input bits 0 0 0 1 1 0 1 0 0 0 1 1 0 1 0 0 0 1 1 0 1 on successive edges give the output 0 0 0 0 0 0 1 0 0 0 0 0 0 1 0 0 0 0 0 0 1 after each of those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
