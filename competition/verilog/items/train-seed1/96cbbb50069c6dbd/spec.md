Write a synthesizable Verilog module named `stage_d3d8a3`.

Ports:
- input        clk
- input         srst
- input         step
- output [3:0]  cnt
- output        done

Implement a counter that cycles through the 9 values 0..8 in increasing order. `cnt` is the registered count. `srst` is a synchronous reset, active high: on a rising edge where it is active, `cnt` becomes 0 and `done` becomes 0. The count advances by one step on each rising edge of `clk` where `step` is 1 (`cnt` increments by 1, and from 8 it wraps to 0) and keeps its value otherwise. `done` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`step` was 1 and the count went from 8 to 0), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

Worked example: After a reset edge `cnt` = 0 and `done` = 0. Holding `step` at 1, the edges that follow give (cnt, done) = (1, 0), (2, 0), (3, 0), ..., and edges 7 to 10 after the reset give (7, 0), (8, 0), (0, 1), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
