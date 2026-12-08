Write a synthesizable Verilog module named `core_58369f`.

Ports:
- input  [3:0]  req
- output [3:0]  grant
- output        valid

No clock. `valid` is 1 exactly when at least one bit of `req` is 1. When some bit of `req` is 1, `valid` is 1 and `grant` has exactly one bit set: the bit at the same position as the highest-numbered (most significant) 1 bit of `req`; all other 1 bits of `req` are ignored. With `req` = 0 the outputs are `valid` = 0 and `grant` = all zeros. Worked example: req = 4'b1011 -> grant = 4'b1000, valid = 1.
