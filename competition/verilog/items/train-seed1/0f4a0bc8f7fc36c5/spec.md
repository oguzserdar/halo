Write a synthesizable Verilog module named `stage_6c3a77`.

Ports:
- input        clk
- input         rst_n
- input         en
- output [2:0]  count
- output        wrap

Behaviour: a modulo-5 up counter on the rising edge of `clk`. `rst_n` is a synchronous reset, active low: on a rising edge where it is active, `count` becomes 0 and `wrap` becomes 0. Otherwise, on an edge where `en` is 1, `count` increments by 1, and from 4 it wraps to 0; when `en` is 0 the count holds. `wrap` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`en` was 1 and the count went from 4 to 0), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

Example: After a reset edge `count` = 0 and `wrap` = 0. Holding `en` at 1, the edges that follow give (count, wrap) = (1, 0), (2, 0), (3, 0), ..., and edges 3 to 6 after the reset give (3, 0), (4, 0), (0, 1), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
