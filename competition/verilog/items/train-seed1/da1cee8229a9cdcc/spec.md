Write a synthesizable Verilog module named `engine_e02194`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [1:0]  q
- output        tc

Sequential circuit, rising edge of `clk`, synchronous controls only. `q` counts down modulo 3: `q` decrements by 1, and from 0 it wraps to 2, but only on edges where `ce` is 1. `clr_n` is a synchronous reset, active low: on a rising edge where it is active, `q` becomes 2. `tc` is the terminal-count flag, a function of the current count only: it is 1 exactly while `q` equals 0 (whatever `ce` is), and 0 otherwise.

After a reset edge `q` = 2 and `tc` = 0. Holding `ce` at 1, the edges that follow give (q, tc) = (1, 0), (0, 1), (2, 0), ..., and edges 1 to 4 after the reset give (1, 0), (0, 1), (2, 0), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
