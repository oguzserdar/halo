Write a synthesizable Verilog module named `path_1e3b99`.

Ports:
- input        clk
- input         reset_n
- input         enable
- output [3:0]  value
- output        tick

Implement a counter that cycles through the 11 values 0..10 in decreasing order. `value` is the registered count. `reset_n` is a synchronous reset, active low: on a rising edge where it is active, `value` becomes 10 and `tick` becomes 0. The count advances by one step on each rising edge of `clk` where `enable` is 1 (`value` decrements by 1, and from 0 it wraps to 10) and keeps its value otherwise. `tick` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`enable` was 1 and the count went from 0 to 10), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

Worked example: After a reset edge `value` = 10 and `tick` = 0. Holding `enable` at 1, the edges that follow give (value, tick) = (9, 0), (8, 0), (7, 0), ..., and edges 9 to 12 after the reset give (1, 0), (0, 0), (10, 1), (9, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
