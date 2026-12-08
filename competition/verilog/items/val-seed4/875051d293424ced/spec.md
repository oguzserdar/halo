Write a synthesizable Verilog module named `logic_a55d3e`.

Ports:
- input        clk
- input         rst
- input         a
- output        q

Sequential circuit (rising edge of `clk`, synchronous controls). It stretches a trigger into a busy window of 4 cycles: after an edge that accepts a trigger, `q` reads 1 for the next 4 observations (counting the one right after that edge) and 0 after that unless another trigger is accepted. A trigger is accepted only at a rising edge where `a` is 1 and `q` is 0 just before that edge; while `q` is 1, `a` is ignored (holding `a` at 1 starts a new period as soon as the old one has ended). Reset `rst` is synchronous and active high; it clears `q` at the next rising edge.

Example: just after reset, with `a` = 0, 1, 0, 0, 0, 0, 0 at successive rising edges, `q` = 0, 1, 1, 1, 1, 0, 0 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
