Write a synthesizable Verilog module named `path_08dfea`.

Ports:
- input  [7:0]  a
- output [7:0]  q
- output        v

Combinational priority logic over the 8 request bits of `a` (bit 0 is the least significant). The highest-numbered set bit has priority. When some bit of `a` is 1, `v` is 1 and `q` has exactly one bit set: the bit at the same position as the highest-numbered (most significant) 1 bit of `a`; all other 1 bits of `a` are ignored. If no bit of `a` is set, drive `v` = 0 and `q` = all zeros. For instance, a = 8'b10111110 produces q = 8'b10000000 and v = 1.
