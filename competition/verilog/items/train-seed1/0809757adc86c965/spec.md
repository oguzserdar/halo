Write a synthesizable Verilog module named `path_f7e208`.

Ports:
- input  [5:0]  req
- output [2:0]  idx
- output        valid

No clock. `valid` is 1 exactly when at least one bit of `req` is 1. When some bit of `req` is 1, `valid` is 1 and `idx` is the bit position (0 to 5) of the highest-numbered (most significant) 1 bit of `req`; all other 1 bits are ignored. With `req` = 0 the outputs are `valid` = 0 and `idx` = 0. Worked example: req = 6'b100110 -> idx = 5, valid = 1.
