Write a synthesizable Verilog module named `stage_4074cc`.

Ports:
- input        clk
- input         reset
- input         enable
- output [2:0]  value
- output        tick

Sequential circuit, rising edge of `clk`, synchronous controls only. `value` counts down modulo 8: `value` decrements by 1, and from 0 it wraps to 7, but only on edges where `enable` is 1. `reset` is a synchronous reset, active high: on a rising edge where it is active, `value` becomes 7. `tick` is the terminal-count flag, a function of the current count only: it is 1 exactly while `value` equals 0 (whatever `enable` is), and 0 otherwise.

After a reset edge `value` = 7 and `tick` = 0. Holding `enable` at 1, the edges that follow give (value, tick) = (6, 0), (5, 0), (4, 0), ..., and edges 6 to 9 after the reset give (1, 0), (0, 1), (7, 0), (6, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
