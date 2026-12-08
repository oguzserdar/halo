Write a synthesizable Verilog module named `unit_a755e4`.

Ports:
- input  [5:0]  din
- output [5:0]  y
- output        nz

No clock. `nz` is 1 exactly when at least one bit of `din` is 1. When some bit of `din` is 1, `nz` is 1 and `y` has exactly one bit set: the bit at the same position as the highest-numbered (most significant) 1 bit of `din`; all other 1 bits of `din` are ignored. With `din` = 0 the outputs are `nz` = 0 and `y` = all zeros. Worked example: din = 6'b110111 -> y = 6'b100000, nz = 1.
