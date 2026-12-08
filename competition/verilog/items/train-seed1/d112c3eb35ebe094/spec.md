Write a synthesizable Verilog module named `logic_e6937b`.

Ports:
- input        clk
- input         rst_n
- input         en
- output [3:0]  count
- output        wrap

Behaviour: a modulo-11 down counter on the rising edge of `clk`. `rst_n` is a synchronous reset, active low: on a rising edge where it is active, `count` becomes 10. Otherwise, on an edge where `en` is 1, `count` decrements by 1, and from 0 it wraps to 10; when `en` is 0 the count holds. `wrap` is the terminal-count flag, a function of the current count only: it is 1 exactly while `count` equals 0 (whatever `en` is), and 0 otherwise.

Example: After a reset edge `count` = 10 and `wrap` = 0. Holding `en` at 1, the edges that follow give (count, wrap) = (9, 0), (8, 0), (7, 0), ..., and edges 9 to 12 after the reset give (1, 0), (0, 1), (10, 0), (9, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
