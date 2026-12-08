Write a synthesizable Verilog module named `engine_f6ca16`.

Ports:
- input  [8:0]  x
- output [8:0]  sel
- output        any

No clock. `any` is 1 exactly when at least one bit of `x` is 1. When some bit of `x` is 1, `any` is 1 and `sel` has exactly one bit set: the bit at the same position as the lowest-numbered (least significant) 1 bit of `x`; all other 1 bits of `x` are ignored. With `x` = 0 the outputs are `any` = 0 and `sel` = all zeros. Worked example: x = 9'b111011010 -> sel = 9'b000000010, any = 1.
