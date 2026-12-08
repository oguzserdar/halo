Write a synthesizable Verilog module named `unit_0a6057`.

Ports:
- input        clk
- input         reset_n
- input         enable
- output [2:0]  value
- output        tick

Implement a counter that cycles through the 5 values 0..4 in decreasing order. `value` is the registered count. `reset_n` is a synchronous reset, active low: on a rising edge where it is active, `value` becomes 4. The count advances by one step on each rising edge of `clk` where `enable` is 1 (`value` decrements by 1, and from 0 it wraps to 4) and keeps its value otherwise. `tick` is the terminal-count flag, a function of the current count only: it is 1 exactly while `value` equals 0 (whatever `enable` is), and 0 otherwise.

Worked example: After a reset edge `value` = 4 and `tick` = 0. Holding `enable` at 1, the edges that follow give (value, tick) = (3, 0), (2, 0), (1, 0), ..., and edges 3 to 6 after the reset give (1, 0), (0, 1), (4, 0), (3, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
