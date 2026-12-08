Write a synthesizable Verilog module named `cell_8d01b0`.

Ports:
- input  [3:0]  a
- input  [3:0]  b
- output        is_ne
- output        is_ge

Combinational logic only. Interpret `a` and `b` as unsigned integers of 4 bits and drive the relation flags: `is_ne` is 1 exactly when a is not equal to b. `is_ge` is 1 exactly when a is greater than or equal to b. Worked example: a = 4'b0100 = 4, b = 4'b1101 = 13 -> is_ne = 1, is_ge = 0.
