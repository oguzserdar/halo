Write a synthesizable Verilog module named `logic_d51d01`.

Ports:
- input        clk
- input         rst_n
- input         trig
- output        busy
- output        done

Behaviour: sequential, rising edge of `clk`. `busy` goes to 1 after the rising edge at which a trigger is accepted and stays 1 for exactly 3 clock cycles (the 3 edges starting with that one), then returns to 0. A trigger is accepted only at a rising edge where `trig` is 1 and `busy` is 0 just before that edge; while `busy` is 1, `trig` is ignored (holding `trig` at 1 starts a new period as soon as the old one has ended). `done` is 1 for exactly the one cycle after the edge at which a period ends (the edge after which `busy` drops to 0), and 0 otherwise; a period that is restarted by a new trigger does not end. `rst_n` is a synchronous reset, active low: on a rising edge where it is active, `busy` becomes 0 and `done` becomes 0 and any period in progress is abandoned.

Example: just after reset, with `trig` = 0, 1, 0, 0, 0, 0 at successive rising edges, `busy` = 0, 1, 1, 1, 0, 0 and `done` = 0, 0, 0, 0, 1, 0 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
