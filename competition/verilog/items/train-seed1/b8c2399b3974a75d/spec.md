Write a synthesizable Verilog module named `logic_ee7d61`.

Ports:
- input  [4:0]  din
- output [4:0]  y
- output        nz

Behaviour (purely combinational): When some bit of `din` is 1, `nz` is 1 and `y` has exactly one bit set: the bit at the same position as the lowest-numbered (least significant) 1 bit of `din`; all other 1 bits of `din` are ignored. When `din` is all zeros, `nz` is 0 and `y` is all zeros. Example: din = 5'b10010 gives y = 5'b00010, nz = 1.
