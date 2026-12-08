Write a synthesizable Verilog module named `block_41f76c`.

Ports:
- input        clk
- input         rst_n
- input         a
- output        q

Behaviour: sequential, rising edge of `clk`. `q` goes to 1 after the rising edge at which a trigger is accepted and stays 1 for exactly 12 clock cycles (the 12 edges starting with that one), then returns to 0. A trigger is accepted only at a rising edge where `a` is 1 and `q` is 0 just before that edge; while `q` is 1, `a` is ignored (holding `a` at 1 starts a new period as soon as the old one has ended). `rst_n` is a synchronous reset, active low: on a rising edge where it is active, `q` becomes 0 and any period in progress is abandoned.

Example: just after reset, with `a` = 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 at successive rising edges, `q` = 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
