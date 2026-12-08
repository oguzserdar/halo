Write a synthesizable Verilog module named `path_73eeb5`.

Ports:
- input        clk
- input        reset
- input        din
- output       found

Behaviour: `din` carries one bit per rising edge of `clk`. On each rising edge, `found` is updated to 1 if the last 7 eligible bits (including the one sampled on this edge, oldest first) are 1111101, and to 0 otherwise. Only bits received after the last reset and after the last match are eligible: once a match is reported, the bits that formed it are discarded, so matches never overlap. `reset` is a synchronous reset, active high: on a rising edge where it is active, `found` becomes 0 and every bit received before is forgotten. Example, starting right after a reset edge: input bits 1 1 1 1 1 0 1 1 1 1 1 0 1 1 1 1 1 1 0 1 on successive edges give the output 0 0 0 0 0 0 1 0 0 0 0 0 0 0 0 0 0 0 0 1 after each of those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
