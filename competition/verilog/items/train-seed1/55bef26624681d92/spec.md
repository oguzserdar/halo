Write a synthesizable Verilog module named `path_d736fa`.

Ports:
- input        clk
- input         reset
- input         enable
- output [3:0]  value
- output        tick

Implement a counter that cycles through the 11 values 0..10 in increasing order. `value` is the registered count. `reset` is a synchronous reset, active high: on a rising edge where it is active, `value` becomes 0. The count advances by one step on each rising edge of `clk` where `enable` is 1 (`value` increments by 1, and from 10 it wraps to 0) and keeps its value otherwise. `tick` is the terminal-count flag, a function of the current count only: it is 1 exactly while `value` equals 10 (whatever `enable` is), and 0 otherwise.

Worked example: After a reset edge `value` = 0 and `tick` = 0. Holding `enable` at 1, the edges that follow give (value, tick) = (1, 0), (2, 0), (3, 0), ..., and edges 9 to 12 after the reset give (9, 0), (10, 1), (0, 0), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
