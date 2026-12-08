Write a synthesizable Verilog module named `stage_c4045e`.

Ports:
- input        clk
- input         reset
- input         enable
- output [3:0]  value
- output        tick

Implement a counter that cycles through the 10 values 0..9 in decreasing order. `value` is the registered count. `reset` is a synchronous reset, active high: on a rising edge where it is active, `value` becomes 9. The count advances by one step on each rising edge of `clk` where `enable` is 1 (`value` decrements by 1, and from 0 it wraps to 9) and keeps its value otherwise. `tick` is the terminal-count flag, a function of the current count only: it is 1 exactly while `value` equals 0 (whatever `enable` is), and 0 otherwise.

Worked example: After a reset edge `value` = 9 and `tick` = 0. Holding `enable` at 1, the edges that follow give (value, tick) = (8, 0), (7, 0), (6, 0), ..., and edges 8 to 11 after the reset give (1, 0), (0, 1), (9, 0), (8, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
