Write a synthesizable Verilog module named `stage_c8973e`.

Ports:
- input        clk
- input         clr_n
- input         go
- output        pulse

Sequential circuit (rising edge of `clk`, synchronous controls). It stretches a trigger into a busy window of 12 cycles: after an edge that accepts a trigger, `pulse` reads 1 for the next 12 observations (counting the one right after that edge) and 0 after that unless another trigger is accepted. A trigger is accepted at every rising edge where `go` is 1, even while `pulse` is already 1; accepting it restarts the full 12-cycle period. Reset `clr_n` is synchronous and active low; it clears `pulse` at the next rising edge.

Example: just after reset, with `go` = 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 at successive rising edges, `pulse` = 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
