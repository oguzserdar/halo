Write a synthesizable Verilog module named `path_5b78c6`.

Ports:
- input  [7:0]  a
- output [7:0]  q
- output        v

No clock. `v` is 1 exactly when at least one bit of `a` is 1. When some bit of `a` is 1, `v` is 1 and `q` has exactly one bit set: the bit at the same position as the lowest-numbered (least significant) 1 bit of `a`; all other 1 bits of `a` are ignored. With `a` = 0 the outputs are `v` = 0 and `q` = all zeros. Worked example: a = 8'b00000110 -> q = 8'b00000010, v = 1.
