Write a synthesizable Verilog module named `engine_e75ae5`.

Ports:
- input        clk
- input         clr
- input         ce
- output [2:0]  q
- output        tc

Behaviour: a modulo-6 up counter on the rising edge of `clk`. `clr` is a synchronous reset, active high: on a rising edge where it is active, `q` becomes 0. Otherwise, on an edge where `ce` is 1, `q` increments by 1, and from 5 it wraps to 0; when `ce` is 0 the count holds. `tc` is the terminal-count flag, a function of the current count only: it is 1 exactly while `q` equals 5 (whatever `ce` is), and 0 otherwise.

Example: After a reset edge `q` = 0 and `tc` = 0. Holding `ce` at 1, the edges that follow give (q, tc) = (1, 0), (2, 0), (3, 0), ..., and edges 4 to 7 after the reset give (4, 0), (5, 1), (0, 0), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
