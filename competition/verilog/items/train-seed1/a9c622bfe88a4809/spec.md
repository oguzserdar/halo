Write a synthesizable Verilog module named `unit_e13dfd`.

Ports:
- input        clk
- input         srst_n
- input         step
- output [2:0]  cnt
- output        done

Behaviour: a modulo-7 up counter on the rising edge of `clk`. `srst_n` is a synchronous reset, active low: on a rising edge where it is active, `cnt` becomes 0 and `done` becomes 0. Otherwise, on an edge where `step` is 1, `cnt` increments by 1, and from 6 it wraps to 0; when `step` is 0 the count holds. `done` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`step` was 1 and the count went from 6 to 0), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

Example: After a reset edge `cnt` = 0 and `done` = 0. Holding `step` at 1, the edges that follow give (cnt, done) = (1, 0), (2, 0), (3, 0), ..., and edges 5 to 8 after the reset give (5, 0), (6, 0), (0, 1), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
