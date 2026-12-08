Write a synthesizable Verilog module named `cell_a1b88b`.

Ports:
- input  [2:0]  lhs
- input  [2:0]  rhs
- output        f_ne
- output        f_lt
- output        f_ge

Combinational logic only. Interpret `lhs` and `rhs` as unsigned integers of 3 bits and drive the relation flags: `f_ne` is 1 exactly when lhs is not equal to rhs. `f_lt` is 1 exactly when lhs is less than rhs. `f_ge` is 1 exactly when lhs is greater than or equal to rhs. Worked example: lhs = 3'b100 = 4, rhs = 3'b010 = 2 -> f_ne = 1, f_lt = 0, f_ge = 1.
