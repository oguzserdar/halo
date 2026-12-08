Write a synthesizable Verilog module named `path_3ad2a3`.

Ports:
- input        clk
- input         reset
- input         start
- output        active
- output        fin

Behaviour: sequential, rising edge of `clk`. `active` goes to 1 after the rising edge at which a trigger is accepted and stays 1 for exactly 6 clock cycles (the 6 edges starting with that one), then returns to 0. A trigger is accepted only at a rising edge where `start` is 1 and `active` is 0 just before that edge; while `active` is 1, `start` is ignored (holding `start` at 1 starts a new period as soon as the old one has ended). `fin` is 1 for exactly the one cycle after the edge at which a period ends (the edge after which `active` drops to 0), and 0 otherwise; a period that is restarted by a new trigger does not end. `reset` is a synchronous reset, active high: on a rising edge where it is active, `active` becomes 0 and `fin` becomes 0 and any period in progress is abandoned.

Example: just after reset, with `start` = 0, 1, 0, 0, 0, 0, 0, 0, 0 at successive rising edges, `active` = 0, 1, 1, 1, 1, 1, 1, 0, 0 and `fin` = 0, 0, 0, 0, 0, 0, 0, 1, 0 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
