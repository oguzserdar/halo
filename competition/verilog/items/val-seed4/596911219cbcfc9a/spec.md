Write a synthesizable Verilog module named `cell_dc8d11`.

Ports:
- input        clk
- input         rst_n
- input         trig
- output        busy
- output        done

Sequential circuit (rising edge of `clk`, synchronous controls). It stretches a trigger into a busy window of 11 cycles: after an edge that accepts a trigger, `busy` reads 1 for the next 11 observations (counting the one right after that edge) and 0 after that unless another trigger is accepted. A trigger is accepted at every rising edge where `trig` is 1, even while `busy` is already 1; accepting it restarts the full 11-cycle period. `done` is 1 for exactly the one cycle after the edge at which a period ends (the edge after which `busy` drops to 0), and 0 otherwise; a period that is restarted by a new trigger does not end. Reset `rst_n` is synchronous and active low; it clears `busy` and `done` becomes 0 at the next rising edge.

Example: just after reset, with `trig` = 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 at successive rising edges, `busy` = 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0 and `done` = 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
