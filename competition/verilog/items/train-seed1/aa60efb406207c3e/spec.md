Write a synthesizable Verilog module named `block_12d923`.

Ports:
- input        clk
- input         clr
- input         ce
- output [3:0]  q
- output        tc

Sequential circuit, rising edge of `clk`, synchronous controls only. `q` counts down modulo 11: `q` decrements by 1, and from 0 it wraps to 10, but only on edges where `ce` is 1. `clr` is a synchronous reset, active high: on a rising edge where it is active, `q` becomes 10 and `tc` becomes 0. `tc` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`ce` was 1 and the count went from 0 to 10), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

After a reset edge `q` = 10 and `tc` = 0. Holding `ce` at 1, the edges that follow give (q, tc) = (9, 0), (8, 0), (7, 0), ..., and edges 9 to 12 after the reset give (1, 0), (0, 0), (10, 1), (9, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
