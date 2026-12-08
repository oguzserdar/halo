Write a synthesizable Verilog module named `block_27b766`.

Ports:
- input        clk
- input        rst_n
- input        x
- output       hit

Behaviour: `x` carries one bit per rising edge of `clk`. On each rising edge, `hit` is updated to 1 if the last 5 eligible bits (including the one sampled on this edge, oldest first) are 11101, and to 0 otherwise. Every bit received since the last reset is eligible, so matches may overlap: the tail of one match can start the next. `rst_n` is a synchronous reset, active low: on a rising edge where it is active, `hit` becomes 0 and every bit received before is forgotten. Example, starting right after a reset edge: input bits 1 1 1 0 1 1 1 0 1 1 1 1 0 1 on successive edges give the output 0 0 0 0 1 0 0 0 1 0 0 0 0 1 after each of those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
