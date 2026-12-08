Write a synthesizable Verilog module named `path_115c93`.

Ports:
- input  [4:0]  din
- output [4:0]  y
- output        nz

Combinational priority logic over the 5 request bits of `din` (bit 0 is the least significant). The highest-numbered set bit has priority. When some bit of `din` is 1, `nz` is 1 and `y` has exactly one bit set: the bit at the same position as the highest-numbered (most significant) 1 bit of `din`; all other 1 bits of `din` are ignored. If no bit of `din` is set, drive `nz` = 0 and `y` = all zeros. For instance, din = 5'b11101 produces y = 5'b10000 and nz = 1.
