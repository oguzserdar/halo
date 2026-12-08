Write a synthesizable Verilog module named `unit_3bbeb5`.

Ports:
- input        clk
- input         srst
- input         step
- output [3:0]  cnt
- output        done

Sequential circuit, rising edge of `clk`, synchronous controls only. `cnt` counts down modulo 10: `cnt` decrements by 1, and from 0 it wraps to 9, but only on edges where `step` is 1. `srst` is a synchronous reset, active high: on a rising edge where it is active, `cnt` becomes 9 and `done` becomes 0. `done` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`step` was 1 and the count went from 0 to 9), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

After a reset edge `cnt` = 9 and `done` = 0. Holding `step` at 1, the edges that follow give (cnt, done) = (8, 0), (7, 0), (6, 0), ..., and edges 8 to 11 after the reset give (1, 0), (0, 0), (9, 1), (8, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
