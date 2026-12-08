Write a synthesizable Verilog module named `logic_62172f`.

Ports:
- input  [8:0]  a
- output [3:0]  enc
- output        v

No clock. `v` is 1 exactly when at least one bit of `a` is 1. When some bit of `a` is 1, `v` is 1 and `enc` is the bit position (0 to 8) of the highest-numbered (most significant) 1 bit of `a`; all other 1 bits are ignored. With `a` = 0 the outputs are `v` = 0 and `enc` = 0. Worked example: a = 9'b111101010 -> enc = 8, v = 1.
