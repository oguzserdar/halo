Write a synthesizable Verilog module named `logic_4bd95d`.

Ports:
- input        clk
- input         srst_n
- input         step
- output [2:0]  cnt
- output        done

Sequential circuit, rising edge of `clk`, synchronous controls only. `cnt` counts up modulo 7: `cnt` increments by 1, and from 6 it wraps to 0, but only on edges where `step` is 1. `srst_n` is a synchronous reset, active low: on a rising edge where it is active, `cnt` becomes 0. `done` is the terminal-count flag, a function of the current count only: it is 1 exactly while `cnt` equals 6 (whatever `step` is), and 0 otherwise.

After a reset edge `cnt` = 0 and `done` = 0. Holding `step` at 1, the edges that follow give (cnt, done) = (1, 0), (2, 0), (3, 0), ..., and edges 5 to 8 after the reset give (5, 0), (6, 1), (0, 0), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
