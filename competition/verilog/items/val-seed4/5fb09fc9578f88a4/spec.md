Write a synthesizable Verilog module named `core_51657d`.

Ports:
- input        clk
- input         reset_n
- input         start
- output        active

Sequential circuit (rising edge of `clk`, synchronous controls). It stretches a trigger into a busy window of 11 cycles: after an edge that accepts a trigger, `active` reads 1 for the next 11 observations (counting the one right after that edge) and 0 after that unless another trigger is accepted. A trigger is accepted only at a rising edge where `start` is 1 and `active` is 0 just before that edge; while `active` is 1, `start` is ignored (holding `start` at 1 starts a new period as soon as the old one has ended). Reset `reset_n` is synchronous and active low; it clears `active` at the next rising edge.

Example: just after reset, with `start` = 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 at successive rising edges, `active` = 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
