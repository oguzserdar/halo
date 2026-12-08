Write a synthesizable Verilog module named `block_8f2baa`.

Ports:
- input        clk
- input         rst_n
- input         en
- output [3:0]  count
- output        wrap

Sequential circuit, rising edge of `clk`, synchronous controls only. `count` counts down modulo 9: `count` decrements by 1, and from 0 it wraps to 8, but only on edges where `en` is 1. `rst_n` is a synchronous reset, active low: on a rising edge where it is active, `count` becomes 8. `wrap` is the terminal-count flag, a function of the current count only: it is 1 exactly while `count` equals 0 (whatever `en` is), and 0 otherwise.

After a reset edge `count` = 8 and `wrap` = 0. Holding `en` at 1, the edges that follow give (count, wrap) = (7, 0), (6, 0), (5, 0), ..., and edges 7 to 10 after the reset give (1, 0), (0, 1), (8, 0), (7, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
