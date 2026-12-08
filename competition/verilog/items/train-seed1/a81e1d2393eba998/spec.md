Write a synthesizable Verilog module named `logic_713f49`.

Ports:
- input        clk
- input         rst_n
- input         en
- output [1:0]  count
- output        wrap

Implement a counter that cycles through the 4 values 0..3 in increasing order. `count` is the registered count. `rst_n` is a synchronous reset, active low: on a rising edge where it is active, `count` becomes 0. The count advances by one step on each rising edge of `clk` where `en` is 1 (`count` increments by 1, and from 3 it wraps to 0) and keeps its value otherwise. `wrap` is the terminal-count flag, a function of the current count only: it is 1 exactly while `count` equals 3 (whatever `en` is), and 0 otherwise.

Worked example: After a reset edge `count` = 0 and `wrap` = 0. Holding `en` at 1, the edges that follow give (count, wrap) = (1, 0), (2, 0), (3, 1), ..., and edges 2 to 5 after the reset give (2, 0), (3, 1), (0, 0), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
