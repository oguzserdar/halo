Write a synthesizable Verilog module named `path_7821d9`.

Ports:
- input  [6:0]  din
- output [2:0]  y
- output        nz

Behaviour (purely combinational): When some bit of `din` is 1, `nz` is 1 and `y` is the bit position (0 to 6) of the highest-numbered (most significant) 1 bit of `din`; all other 1 bits are ignored. When `din` is all zeros, `nz` is 0 and `y` is 0. Example: din = 7'b1001111 gives y = 6, nz = 1.
