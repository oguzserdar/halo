Write a synthesizable Verilog module named `unit_c884f3`.

Ports:
- input  [2:0]  a
- input  [2:0]  b
- output        f_ne
- output        f_le
- output        f_gt

Combinational logic only. Interpret `a` and `b` as two's-complement signed integers of 3 bits and drive the relation flags: `f_ne` is 1 exactly when a is not equal to b. `f_le` is 1 exactly when a is less than or equal to b. `f_gt` is 1 exactly when a is greater than b. Worked example: a = 3'b110 = -2, b = 3'b011 = 3 -> f_ne = 1, f_le = 1, f_gt = 0.
