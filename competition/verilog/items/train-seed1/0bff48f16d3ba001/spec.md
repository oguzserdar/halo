Write a synthesizable Verilog module named `core_a911bc`.

Ports:
- input  [7:0]  din
- output [2:0]  y
- output        nz

No clock. `nz` is 1 exactly when at least one bit of `din` is 1. When some bit of `din` is 1, `nz` is 1 and `y` is the bit position (0 to 7) of the highest-numbered (most significant) 1 bit of `din`; all other 1 bits are ignored. With `din` = 0 the outputs are `nz` = 0 and `y` = 0. Worked example: din = 8'b11001010 -> y = 7, nz = 1.
