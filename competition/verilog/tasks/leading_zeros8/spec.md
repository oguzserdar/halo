Write a synthesizable Verilog module named `leading_zeros8`.

Ports:
- input  [7:0] x
- output [3:0] lz

Behaviour (purely combinational): `lz` is the number of consecutive 0 bits in `x` starting from bit 7 and moving down, before the first 1. x = 8'b1xxx_xxxx gives 0, x = 8'b0001_0110 gives 3, and x = 0 gives 8.
