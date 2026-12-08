Write a synthesizable Verilog module named `block_b06090`.

Ports:
- input        clk
- input         rst_n
- input         trig
- output        busy

Sequential circuit (rising edge of `clk`, synchronous controls). It stretches a trigger into a busy window of 9 cycles: after an edge that accepts a trigger, `busy` reads 1 for the next 9 observations (counting the one right after that edge) and 0 after that unless another trigger is accepted. A trigger is accepted at every rising edge where `trig` is 1, even while `busy` is already 1; accepting it restarts the full 9-cycle period. Reset `rst_n` is synchronous and active low; it clears `busy` at the next rising edge.

Example: just after reset, with `trig` = 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 at successive rising edges, `busy` = 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
