Write a synthesizable Verilog module named `unit_04f729`.

Ports:
- input  [3:0]  a
- input  [3:0]  b
- output        is_ne
- output        is_lt
- output        is_gt

Combinational logic only. Interpret `a` and `b` as unsigned integers of 4 bits and drive the relation flags: `is_ne` is 1 exactly when a is not equal to b. `is_lt` is 1 exactly when a is less than b. `is_gt` is 1 exactly when a is greater than b. Worked example: a = 4'b1000 = 8, b = 4'b0100 = 4 -> is_ne = 1, is_lt = 0, is_gt = 1.
