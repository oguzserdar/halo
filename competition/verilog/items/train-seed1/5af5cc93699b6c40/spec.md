Write a synthesizable Verilog module named `logic_37a41c`.

Ports:
- input        clk
- input         reset
- input         enable
- output [3:0]  value
- output        tick

Sequential circuit, rising edge of `clk`, synchronous controls only. `value` counts up modulo 9: `value` increments by 1, and from 8 it wraps to 0, but only on edges where `enable` is 1. `reset` is a synchronous reset, active high: on a rising edge where it is active, `value` becomes 0. `tick` is the terminal-count flag, a function of the current count only: it is 1 exactly while `value` equals 8 (whatever `enable` is), and 0 otherwise.

After a reset edge `value` = 0 and `tick` = 0. Holding `enable` at 1, the edges that follow give (value, tick) = (1, 0), (2, 0), (3, 0), ..., and edges 7 to 10 after the reset give (7, 0), (8, 1), (0, 0), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
