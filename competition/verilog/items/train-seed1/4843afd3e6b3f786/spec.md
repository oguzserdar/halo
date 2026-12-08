Write a synthesizable Verilog module named `engine_e1f952`.

Ports:
- input        clk
- input         srst_n
- input         step
- output [3:0]  cnt
- output        done

Behaviour: a modulo-11 up counter on the rising edge of `clk`. `srst_n` is a synchronous reset, active low: on a rising edge where it is active, `cnt` becomes 0. Otherwise, on an edge where `step` is 1, `cnt` increments by 1, and from 10 it wraps to 0; when `step` is 0 the count holds. `done` is the terminal-count flag, a function of the current count only: it is 1 exactly while `cnt` equals 10 (whatever `step` is), and 0 otherwise.

Example: After a reset edge `cnt` = 0 and `done` = 0. Holding `step` at 1, the edges that follow give (cnt, done) = (1, 0), (2, 0), (3, 0), ..., and edges 9 to 12 after the reset give (9, 0), (10, 1), (0, 0), (1, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
