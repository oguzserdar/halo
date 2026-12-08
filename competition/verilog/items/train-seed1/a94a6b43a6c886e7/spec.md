Write a synthesizable Verilog module named `cell_5d9b71`.

Ports:
- input        clk
- input         clr
- input         ce
- output [1:0]  q
- output        tc

Implement a counter that cycles through the 3 values 0..2 in increasing order. `q` is the registered count. `clr` is a synchronous reset, active high: on a rising edge where it is active, `q` becomes 0. The count advances by one step on each rising edge of `clk` where `ce` is 1 (`q` increments by 1, and from 2 it wraps to 0) and keeps its value otherwise. `tc` is the terminal-count flag, a function of the current count only: it is 1 exactly while `q` equals 2 (whatever `ce` is), and 0 otherwise.

Worked example: After a reset edge `q` = 0 and `tc` = 0. Holding `ce` at 1, the edges that follow give (q, tc) = (1, 0), (2, 1), (0, 0), ..., and edges 1 to 4 after the reset give (1, 0), (2, 1), (0, 0), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
