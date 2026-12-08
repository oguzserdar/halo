Write a synthesizable Verilog module named `block_6abadf`.

Ports:
- input  [3:0]  x
- output [1:0]  pos
- output        any

Combinational priority logic over the 4 request bits of `x` (bit 0 is the least significant). The highest-numbered set bit has priority. When some bit of `x` is 1, `any` is 1 and `pos` is the bit position (0 to 3) of the highest-numbered (most significant) 1 bit of `x`; all other 1 bits are ignored. If no bit of `x` is set, drive `any` = 0 and `pos` = 0. For instance, x = 4'b0011 produces pos = 1 and any = 1.
