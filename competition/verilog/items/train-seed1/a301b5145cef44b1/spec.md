Write a synthesizable Verilog module named `path_7db362`.

Ports:
- input        clk
- input         clr
- input         ce
- output [3:0]  q
- output        tc

Implement a counter that cycles through the 9 values 0..8 in decreasing order. `q` is the registered count. `clr` is a synchronous reset, active high: on a rising edge where it is active, `q` becomes 8. The count advances by one step on each rising edge of `clk` where `ce` is 1 (`q` decrements by 1, and from 0 it wraps to 8) and keeps its value otherwise. `tc` is the terminal-count flag, a function of the current count only: it is 1 exactly while `q` equals 0 (whatever `ce` is), and 0 otherwise.

Worked example: After a reset edge `q` = 8 and `tc` = 0. Holding `ce` at 1, the edges that follow give (q, tc) = (7, 0), (6, 0), (5, 0), ..., and edges 7 to 10 after the reset give (1, 0), (0, 1), (8, 0), (7, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
