Write a synthesizable Verilog module named `block_ab08ff`.

Ports:
- input  [9:0]  din
- output [3:0]  y
- output        nz

Behaviour (purely combinational): When some bit of `din` is 1, `nz` is 1 and `y` is the bit position (0 to 9) of the lowest-numbered (least significant) 1 bit of `din`; all other 1 bits are ignored. When `din` is all zeros, `nz` is 0 and `y` is 0. Example: din = 10'b0000110110 gives y = 1, nz = 1.
