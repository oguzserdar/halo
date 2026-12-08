Write a synthesizable Verilog module named `block_379dd6`.

Ports:
- input  [4:0]  x
- output [2:0]  pos
- output        any

No clock. `any` is 1 exactly when at least one bit of `x` is 1. When some bit of `x` is 1, `any` is 1 and `pos` is the bit position (0 to 4) of the highest-numbered (most significant) 1 bit of `x`; all other 1 bits are ignored. With `x` = 0 the outputs are `any` = 0 and `pos` = 0. Worked example: x = 5'b11100 -> pos = 4, any = 1.
