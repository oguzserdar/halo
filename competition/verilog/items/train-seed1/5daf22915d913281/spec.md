Write a synthesizable Verilog module named `core_3e9ea6`.

Ports:
- input        clk
- input         clr
- input         ce
- output [1:0]  q
- output        tc

Sequential circuit, rising edge of `clk`, synchronous controls only. `q` counts up modulo 4: `q` increments by 1, and from 3 it wraps to 0, but only on edges where `ce` is 1. `clr` is a synchronous reset, active high: on a rising edge where it is active, `q` becomes 0 and `tc` becomes 0. `tc` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`ce` was 1 and the count went from 3 to 0), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

After a reset edge `q` = 0 and `tc` = 0. Holding `ce` at 1, the edges that follow give (q, tc) = (1, 0), (2, 0), (3, 0), ..., and edges 2 to 5 after the reset give (2, 0), (3, 0), (0, 1), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
