Write a synthesizable Verilog module named `block_ca3bfd`.

Ports:
- input        clk
- input         reset
- input         enable
- output [2:0]  value
- output        tick

Sequential circuit, rising edge of `clk`, synchronous controls only. `value` counts down modulo 7: `value` decrements by 1, and from 0 it wraps to 6, but only on edges where `enable` is 1. `reset` is a synchronous reset, active high: on a rising edge where it is active, `value` becomes 6. `tick` is the terminal-count flag, a function of the current count only: it is 1 exactly while `value` equals 0 (whatever `enable` is), and 0 otherwise.

After a reset edge `value` = 6 and `tick` = 0. Holding `enable` at 1, the edges that follow give (value, tick) = (5, 0), (4, 0), (3, 0), ..., and edges 5 to 8 after the reset give (1, 0), (0, 1), (6, 0), (5, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
