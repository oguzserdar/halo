Write a synthesizable Verilog module named `core_3611d2`.

Ports:
- input        clk
- input         clr
- input         ce
- output [1:0]  q
- output        tc

Behaviour: a modulo-3 up counter on the rising edge of `clk`. `clr` is a synchronous reset, active high: on a rising edge where it is active, `q` becomes 0 and `tc` becomes 0. Otherwise, on an edge where `ce` is 1, `q` increments by 1, and from 2 it wraps to 0; when `ce` is 0 the count holds. `tc` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`ce` was 1 and the count went from 2 to 0), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

Example: After a reset edge `q` = 0 and `tc` = 0. Holding `ce` at 1, the edges that follow give (q, tc) = (1, 0), (2, 0), (0, 1), ..., and edges 1 to 4 after the reset give (1, 0), (2, 0), (0, 1), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
