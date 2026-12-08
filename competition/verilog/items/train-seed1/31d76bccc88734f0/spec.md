Write a synthesizable Verilog module named `stage_7e7214`.

Ports:
- input  [6:0]  x
- output [6:0]  sel
- output        any

No clock. `any` is 1 exactly when at least one bit of `x` is 1. When some bit of `x` is 1, `any` is 1 and `sel` has exactly one bit set: the bit at the same position as the highest-numbered (most significant) 1 bit of `x`; all other 1 bits of `x` are ignored. With `x` = 0 the outputs are `any` = 0 and `sel` = all zeros. Worked example: x = 7'b1100101 -> sel = 7'b1000000, any = 1.
