Write a synthesizable Verilog module named `stage_b50264`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [1:0]  q
- output        tc

Behaviour: a modulo-4 down counter on the rising edge of `clk`. `clr_n` is a synchronous reset, active low: on a rising edge where it is active, `q` becomes 3. Otherwise, on an edge where `ce` is 1, `q` decrements by 1, and from 0 it wraps to 3; when `ce` is 0 the count holds. `tc` is the terminal-count flag, a function of the current count only: it is 1 exactly while `q` equals 0 (whatever `ce` is), and 0 otherwise.

Example: After a reset edge `q` = 3 and `tc` = 0. Holding `ce` at 1, the edges that follow give (q, tc) = (2, 0), (1, 0), (0, 1), ..., and edges 2 to 5 after the reset give (1, 0), (0, 1), (3, 0), (2, 0).

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
