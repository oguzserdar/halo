Write a synthesizable Verilog module named `stage_388f09`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [2:0]  q
- output        tc

Sequential circuit, rising edge of `clk`, synchronous controls only. `q` counts up modulo 6: `q` increments by 1, and from 5 it wraps to 0, but only on edges where `ce` is 1. `clr_n` is a synchronous reset, active low: on a rising edge where it is active, `q` becomes 0 and `tc` becomes 0. `tc` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`ce` was 1 and the count went from 5 to 0), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

After a reset edge `q` = 0 and `tc` = 0. Holding `ce` at 1, the edges that follow give (q, tc) = (1, 0), (2, 0), (3, 0), ..., and edges 4 to 7 after the reset give (4, 0), (5, 0), (0, 1), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
