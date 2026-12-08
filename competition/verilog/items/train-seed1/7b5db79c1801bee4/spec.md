Write a synthesizable Verilog module named `engine_236836`.

Ports:
- input        clk
- input         rst_n
- input         en
- output [3:0]  count
- output        wrap

Implement a counter that cycles through the 12 values 0..11 in decreasing order. `count` is the registered count. `rst_n` is a synchronous reset, active low: on a rising edge where it is active, `count` becomes 11. The count advances by one step on each rising edge of `clk` where `en` is 1 (`count` decrements by 1, and from 0 it wraps to 11) and keeps its value otherwise. `wrap` is the terminal-count flag, a function of the current count only: it is 1 exactly while `count` equals 0 (whatever `en` is), and 0 otherwise.

Worked example: After a reset edge `count` = 11 and `wrap` = 0. Holding `en` at 1, the edges that follow give (count, wrap) = (10, 0), (9, 0), (8, 0), ..., and edges 10 to 13 after the reset give (1, 0), (0, 1), (11, 0), (10, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
