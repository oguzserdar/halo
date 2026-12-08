Write a synthesizable Verilog module named `cell_ecf25e`.

Ports:
- input        clk
- input         clr
- input         ce
- output [3:0]  q
- output        tc

Implement a counter that cycles through the 12 values 0..11 in decreasing order. `q` is the registered count. `clr` is a synchronous reset, active high: on a rising edge where it is active, `q` becomes 11 and `tc` becomes 0. The count advances by one step on each rising edge of `clk` where `ce` is 1 (`q` decrements by 1, and from 0 it wraps to 11) and keeps its value otherwise. `tc` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`ce` was 1 and the count went from 0 to 11), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

Worked example: After a reset edge `q` = 11 and `tc` = 0. Holding `ce` at 1, the edges that follow give (q, tc) = (10, 0), (9, 0), (8, 0), ..., and edges 10 to 13 after the reset give (1, 0), (0, 0), (11, 1), (10, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
