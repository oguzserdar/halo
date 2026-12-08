Write a synthesizable Verilog module named `cell_9c6610`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [2:0]  q
- output        tc

Sequential circuit, rising edge of `clk`, synchronous controls only. `q` counts up modulo 8: `q` increments by 1, and from 7 it wraps to 0, but only on edges where `ce` is 1. `clr_n` is a synchronous reset, active low: on a rising edge where it is active, `q` becomes 0. `tc` is the terminal-count flag, a function of the current count only: it is 1 exactly while `q` equals 7 (whatever `ce` is), and 0 otherwise.

After a reset edge `q` = 0 and `tc` = 0. Holding `ce` at 1, the edges that follow give (q, tc) = (1, 0), (2, 0), (3, 0), ..., and edges 6 to 9 after the reset give (6, 0), (7, 1), (0, 0), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
