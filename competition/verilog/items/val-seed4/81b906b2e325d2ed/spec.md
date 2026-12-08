Write a synthesizable Verilog module named `logic_f0ef80`.

Ports:
- input        clk
- input         rst
- input         a
- output        q
- output        z

Behaviour: sequential, rising edge of `clk`. `q` goes to 1 after the rising edge at which a trigger is accepted and stays 1 for exactly 10 clock cycles (the 10 edges starting with that one), then returns to 0. A trigger is accepted only at a rising edge where `a` is 1 and `q` is 0 just before that edge; while `q` is 1, `a` is ignored (holding `a` at 1 starts a new period as soon as the old one has ended). `z` is 1 for exactly the one cycle after the edge at which a period ends (the edge after which `q` drops to 0), and 0 otherwise; a period that is restarted by a new trigger does not end. `rst` is a synchronous reset, active high: on a rising edge where it is active, `q` becomes 0 and `z` becomes 0 and any period in progress is abandoned.

Example: just after reset, with `a` = 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 at successive rising edges, `q` = 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0 and `z` = 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
