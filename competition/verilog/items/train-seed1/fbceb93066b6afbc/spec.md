Write a synthesizable Verilog module named `stage_de2965`.

Ports:
- input        clk
- input         srst_n
- input         step
- output [1:0]  cnt
- output        done

Sequential circuit, rising edge of `clk`, synchronous controls only. `cnt` counts up modulo 4: `cnt` increments by 1, and from 3 it wraps to 0, but only on edges where `step` is 1. `srst_n` is a synchronous reset, active low: on a rising edge where it is active, `cnt` becomes 0 and `done` becomes 0. `done` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`step` was 1 and the count went from 3 to 0), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

After a reset edge `cnt` = 0 and `done` = 0. Holding `step` at 1, the edges that follow give (cnt, done) = (1, 0), (2, 0), (3, 0), ..., and edges 2 to 5 after the reset give (2, 0), (3, 0), (0, 1), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
