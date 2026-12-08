Write a synthesizable Verilog module named `cell_385637`.

Ports:
- input        clk
- input         clr_n
- input         go
- output        pulse
- output        end_p

Sequential circuit (rising edge of `clk`, synchronous controls). It stretches a trigger into a busy window of 4 cycles: after an edge that accepts a trigger, `pulse` reads 1 for the next 4 observations (counting the one right after that edge) and 0 after that unless another trigger is accepted. A trigger is accepted only at a rising edge where `go` is 1 and `pulse` is 0 just before that edge; while `pulse` is 1, `go` is ignored (holding `go` at 1 starts a new period as soon as the old one has ended). `end_p` is 1 for exactly the one cycle after the edge at which a period ends (the edge after which `pulse` drops to 0), and 0 otherwise; a period that is restarted by a new trigger does not end. Reset `clr_n` is synchronous and active low; it clears `pulse` and `end_p` becomes 0 at the next rising edge.

Example: just after reset, with `go` = 0, 1, 0, 0, 0, 0, 0 at successive rising edges, `pulse` = 0, 1, 1, 1, 1, 0, 0 and `end_p` = 0, 0, 0, 0, 0, 1, 0 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
