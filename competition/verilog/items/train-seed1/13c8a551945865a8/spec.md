Write a synthesizable Verilog module named `cell_f5730f`.

Ports:
- input  [6:0]  a
- input  [6:0]  b
- output        equal
- output        greater
- output        greater_eq

Combinational logic only. Interpret `a` and `b` as two's-complement signed integers of 7 bits and drive the relation flags: `equal` is 1 exactly when a is equal to b. `greater` is 1 exactly when a is greater than b. `greater_eq` is 1 exactly when a is greater than or equal to b. Worked example: a = 7'b0000100 = 4, b = 7'b1010000 = -48 -> equal = 0, greater = 1, greater_eq = 1.
