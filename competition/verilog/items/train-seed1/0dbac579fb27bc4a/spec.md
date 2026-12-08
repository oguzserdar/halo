Write a synthesizable Verilog module named `unit_ffdd5c`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [2:0]  q
- output        tc

Implement a counter that cycles through the 8 values 0..7 in increasing order. `q` is the registered count. `clr_n` is a synchronous reset, active low: on a rising edge where it is active, `q` becomes 0 and `tc` becomes 0. The count advances by one step on each rising edge of `clk` where `ce` is 1 (`q` increments by 1, and from 7 it wraps to 0) and keeps its value otherwise. `tc` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`ce` was 1 and the count went from 7 to 0), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

Worked example: After a reset edge `q` = 0 and `tc` = 0. Holding `ce` at 1, the edges that follow give (q, tc) = (1, 0), (2, 0), (3, 0), ..., and edges 6 to 9 after the reset give (6, 0), (7, 0), (0, 1), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
