Write a synthesizable Verilog module named `stage_6db972`.

Ports:
- input        clk
- input         srst_n
- input         step
- output [2:0]  cnt
- output        done

Implement a counter that cycles through the 8 values 0..7 in decreasing order. `cnt` is the registered count. `srst_n` is a synchronous reset, active low: on a rising edge where it is active, `cnt` becomes 7 and `done` becomes 0. The count advances by one step on each rising edge of `clk` where `step` is 1 (`cnt` decrements by 1, and from 0 it wraps to 7) and keeps its value otherwise. `done` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`step` was 1 and the count went from 0 to 7), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

Worked example: After a reset edge `cnt` = 7 and `done` = 0. Holding `step` at 1, the edges that follow give (cnt, done) = (6, 0), (5, 0), (4, 0), ..., and edges 6 to 9 after the reset give (1, 0), (0, 0), (7, 1), (6, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
