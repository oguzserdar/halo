Write a synthesizable Verilog module named `logic_a2026a`.

Ports:
- input        clk
- input         srst
- input         step
- output [2:0]  cnt
- output        done

Sequential circuit, rising edge of `clk`, synchronous controls only. `cnt` counts down modulo 7: `cnt` decrements by 1, and from 0 it wraps to 6, but only on edges where `step` is 1. `srst` is a synchronous reset, active high: on a rising edge where it is active, `cnt` becomes 6 and `done` becomes 0. `done` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`step` was 1 and the count went from 0 to 6), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

After a reset edge `cnt` = 6 and `done` = 0. Holding `step` at 1, the edges that follow give (cnt, done) = (5, 0), (4, 0), (3, 0), ..., and edges 5 to 8 after the reset give (1, 0), (0, 0), (6, 1), (5, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
