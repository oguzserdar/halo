Write a synthesizable Verilog module named `engine_941458`.

Ports:
- input  [6:0]  x
- output [6:0]  sel
- output        any

Combinational priority logic over the 7 request bits of `x` (bit 0 is the least significant). The lowest-numbered set bit has priority. When some bit of `x` is 1, `any` is 1 and `sel` has exactly one bit set: the bit at the same position as the lowest-numbered (least significant) 1 bit of `x`; all other 1 bits of `x` are ignored. If no bit of `x` is set, drive `any` = 0 and `sel` = all zeros. For instance, x = 7'b1000011 produces sel = 7'b0000001 and any = 1.
