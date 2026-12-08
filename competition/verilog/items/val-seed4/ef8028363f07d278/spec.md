Write a synthesizable Verilog module named `logic_e4e346`.

Ports:
- input        clk
- input         clr_n
- input         go
- output        pulse
- output        end_p

Behaviour: sequential, rising edge of `clk`. `pulse` goes to 1 after the rising edge at which a trigger is accepted and stays 1 for exactly 7 clock cycles (the 7 edges starting with that one), then returns to 0. A trigger is accepted only at a rising edge where `go` is 1 and `pulse` is 0 just before that edge; while `pulse` is 1, `go` is ignored (holding `go` at 1 starts a new period as soon as the old one has ended). `end_p` is 1 for exactly the one cycle after the edge at which a period ends (the edge after which `pulse` drops to 0), and 0 otherwise; a period that is restarted by a new trigger does not end. `clr_n` is a synchronous reset, active low: on a rising edge where it is active, `pulse` becomes 0 and `end_p` becomes 0 and any period in progress is abandoned.

Example: just after reset, with `go` = 0, 1, 0, 0, 0, 0, 0, 0, 0, 0 at successive rising edges, `pulse` = 0, 1, 1, 1, 1, 1, 1, 1, 0, 0 and `end_p` = 0, 0, 0, 0, 0, 0, 0, 0, 1, 0 after those edges.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
