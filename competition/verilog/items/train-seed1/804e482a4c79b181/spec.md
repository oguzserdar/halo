Write a synthesizable Verilog module named `stage_dfd568`.

Ports:
- input        clk
- input         reset_n
- input         enable
- output [3:0]  value
- output        tick

Behaviour: a modulo-11 up counter on the rising edge of `clk`. `reset_n` is a synchronous reset, active low: on a rising edge where it is active, `value` becomes 0 and `tick` becomes 0. Otherwise, on an edge where `enable` is 1, `value` increments by 1, and from 10 it wraps to 0; when `enable` is 0 the count holds. `tick` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`enable` was 1 and the count went from 10 to 0), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

Example: After a reset edge `value` = 0 and `tick` = 0. Holding `enable` at 1, the edges that follow give (value, tick) = (1, 0), (2, 0), (3, 0), ..., and edges 9 to 12 after the reset give (9, 0), (10, 0), (0, 1), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
