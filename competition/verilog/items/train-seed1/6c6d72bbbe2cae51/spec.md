Write a synthesizable Verilog module named `logic_b5b1d8`.

Ports:
- input  [6:0]  a
- output [2:0]  enc
- output        v

No clock. `v` is 1 exactly when at least one bit of `a` is 1. When some bit of `a` is 1, `v` is 1 and `enc` is the bit position (0 to 6) of the lowest-numbered (least significant) 1 bit of `a`; all other 1 bits are ignored. With `a` = 0 the outputs are `v` = 0 and `enc` = 0. Worked example: a = 7'b0101111 -> enc = 0, v = 1.
