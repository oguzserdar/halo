Write a synthesizable Verilog module named `path_1b97c4`.

Ports:
- input  [8:0]  x
- output [8:0]  sel
- output        any

Behaviour (purely combinational): When some bit of `x` is 1, `any` is 1 and `sel` has exactly one bit set: the bit at the same position as the highest-numbered (most significant) 1 bit of `x`; all other 1 bits of `x` are ignored. When `x` is all zeros, `any` is 0 and `sel` is all zeros. Example: x = 9'b011111110 gives sel = 9'b010000000, any = 1.
