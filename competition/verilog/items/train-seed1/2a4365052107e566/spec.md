Write a synthesizable Verilog module named `path_e97cfe`.

Ports:
- input        clk
- input         reset
- input         enable
- output [2:0]  value
- output        tick

Implement a counter that cycles through the 6 values 0..5 in increasing order. `value` is the registered count. `reset` is a synchronous reset, active high: on a rising edge where it is active, `value` becomes 0 and `tick` becomes 0. The count advances by one step on each rising edge of `clk` where `enable` is 1 (`value` increments by 1, and from 5 it wraps to 0) and keeps its value otherwise. `tick` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`enable` was 1 and the count went from 5 to 0), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

Worked example: After a reset edge `value` = 0 and `tick` = 0. Holding `enable` at 1, the edges that follow give (value, tick) = (1, 0), (2, 0), (3, 0), ..., and edges 4 to 7 after the reset give (4, 0), (5, 0), (0, 1), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
