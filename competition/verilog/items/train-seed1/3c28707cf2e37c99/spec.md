Write a synthesizable Verilog module named `stage_be2104`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [3:0]  q
- output        tc

Sequential circuit, rising edge of `clk`, synchronous controls only. `q` counts down modulo 9: `q` decrements by 1, and from 0 it wraps to 8, but only on edges where `ce` is 1. `clr_n` is a synchronous reset, active low: on a rising edge where it is active, `q` becomes 8 and `tc` becomes 0. `tc` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`ce` was 1 and the count went from 0 to 8), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

After a reset edge `q` = 8 and `tc` = 0. Holding `ce` at 1, the edges that follow give (q, tc) = (7, 0), (6, 0), (5, 0), ..., and edges 7 to 10 after the reset give (1, 0), (0, 0), (8, 1), (7, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
