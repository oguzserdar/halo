Write a synthesizable Verilog module named `abs_diff8`.

Ports:
- input  [7:0] a
- input  [7:0] b
- output [7:0] d
- output       a_lt_b

Behaviour (purely combinational), with `a` and `b` unsigned:
- d = |a - b|, the absolute difference (always fits in 8 bits).
- a_lt_b = 1 when a < b, otherwise 0.
