Write a synthesizable Verilog module named `path_cd398f`.

Ports:
- input        clk
- input         rst
- input         en
- output [2:0]  count
- output        wrap

Sequential circuit, rising edge of `clk`, synchronous controls only. `count` counts down modulo 5: `count` decrements by 1, and from 0 it wraps to 4, but only on edges where `en` is 1. `rst` is a synchronous reset, active high: on a rising edge where it is active, `count` becomes 4 and `wrap` becomes 0. `wrap` is a registered one-cycle pulse: on every rising edge it is set to 1 if that edge made the counter wrap (`en` was 1 and the count went from 0 to 4), and to 0 otherwise, so it is 1 for exactly the clock cycle that follows the wrapping edge.

After a reset edge `count` = 4 and `wrap` = 0. Holding `en` at 1, the edges that follow give (count, wrap) = (3, 0), (2, 0), (1, 0), ..., and edges 3 to 6 after the reset give (1, 0), (0, 0), (4, 1), (3, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
