Write a synthesizable Verilog module named `cell_8d484a`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [2:0]  q
- output        tc

Implement a counter that cycles through the 6 values 0..5 in increasing order. `q` is the registered count. `clr_n` is a synchronous reset, active low: on a rising edge where it is active, `q` becomes 0. The count advances by one step on each rising edge of `clk` where `ce` is 1 (`q` increments by 1, and from 5 it wraps to 0) and keeps its value otherwise. `tc` is the terminal-count flag, a function of the current count only: it is 1 exactly while `q` equals 5 (whatever `ce` is), and 0 otherwise.

Worked example: After a reset edge `q` = 0 and `tc` = 0. Holding `ce` at 1, the edges that follow give (q, tc) = (1, 0), (2, 0), (3, 0), ..., and edges 4 to 7 after the reset give (4, 0), (5, 1), (0, 0), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
