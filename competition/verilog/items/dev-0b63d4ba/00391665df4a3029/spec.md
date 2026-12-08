Write a synthesizable Verilog module named `cell_7f4a4d`.

Ports:
- input        clk
- input        reset
- input        din
- output       found

Behaviour: `din` carries one bit per rising edge of `clk`. On each rising edge, `found` is updated to 1 if the last 6 eligible bits (including the one sampled on this edge, oldest first) are 100100, and to 0 otherwise. Every bit received since the last reset is eligible, so matches may overlap: the tail of one match can start the next. `reset` is a synchronous reset, active high: on a rising edge where it is active, `found` becomes 0 and every bit received before is forgotten. Example, starting right after a reset edge: input bits 1 0 0 1 0 0 1 0 0 1 0 0 1 0 0 on successive edges give the output 0 0 0 0 0 1 0 0 1 0 0 1 0 0 1 after each of those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
