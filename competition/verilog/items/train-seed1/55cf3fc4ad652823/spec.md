Write a synthesizable Verilog module named `cell_c30693`.

Ports:
- input  [3:0]  a
- output [3:0]  q
- output        v

Combinational priority logic over the 4 request bits of `a` (bit 0 is the least significant). The lowest-numbered set bit has priority. When some bit of `a` is 1, `v` is 1 and `q` has exactly one bit set: the bit at the same position as the lowest-numbered (least significant) 1 bit of `a`; all other 1 bits of `a` are ignored. If no bit of `a` is set, drive `v` = 0 and `q` = all zeros. For instance, a = 4'b0111 produces q = 4'b0001 and v = 1.
