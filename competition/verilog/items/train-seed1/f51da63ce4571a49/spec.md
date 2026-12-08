Write a synthesizable Verilog module named `engine_761473`.

Ports:
- input        clk
- input         srst
- input         step
- output [2:0]  cnt
- output        done

Sequential circuit, rising edge of `clk`, synchronous controls only. `cnt` counts up modulo 8: `cnt` increments by 1, and from 7 it wraps to 0, but only on edges where `step` is 1. `srst` is a synchronous reset, active high: on a rising edge where it is active, `cnt` becomes 0 and `done` becomes 0. `done` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`step` was 1 and the count went from 7 to 0), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

After a reset edge `cnt` = 0 and `done` = 0. Holding `step` at 1, the edges that follow give (cnt, done) = (1, 0), (2, 0), (3, 0), ..., and edges 6 to 9 after the reset give (6, 0), (7, 0), (0, 1), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
