Write a synthesizable Verilog module named `core_e855dc`.

Ports:
- input        clk
- input         reset
- input         enable
- output [2:0]  value
- output        tick

Behaviour: a modulo-5 up counter on the rising edge of `clk`. `reset` is a synchronous reset, active high: on a rising edge where it is active, `value` becomes 0. Otherwise, on an edge where `enable` is 1, `value` increments by 1, and from 4 it wraps to 0; when `enable` is 0 the count holds. `tick` is the terminal-count flag, a function of the current count only: it is 1 exactly while `value` equals 4 (whatever `enable` is), and 0 otherwise.

Example: After a reset edge `value` = 0 and `tick` = 0. Holding `enable` at 1, the edges that follow give (value, tick) = (1, 0), (2, 0), (3, 0), ..., and edges 3 to 6 after the reset give (3, 0), (4, 1), (0, 0), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
