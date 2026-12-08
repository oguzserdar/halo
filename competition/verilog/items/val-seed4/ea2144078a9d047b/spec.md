Write a synthesizable Verilog module named `logic_608ec5`.

Ports:
- input        clk
- input         rst_n
- input         a
- output        q

Sequential circuit (rising edge of `clk`, synchronous controls). It stretches a trigger into a busy window of 3 cycles: after an edge that accepts a trigger, `q` reads 1 for the next 3 observations (counting the one right after that edge) and 0 after that unless another trigger is accepted. A trigger is accepted at every rising edge where `a` is 1, even while `q` is already 1; accepting it restarts the full 3-cycle period. Reset `rst_n` is synchronous and active low; it clears `q` at the next rising edge.

Example: just after reset, with `a` = 0, 1, 0, 0, 0, 0 at successive rising edges, `q` = 0, 1, 1, 1, 0, 0 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
