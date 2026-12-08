Write a synthesizable Verilog module named `stage_aab1b8`.

Ports:
- input  [3:0]  lhs
- input  [3:0]  rhs
- output        f_le
- output        f_ge

Combinational logic only. Interpret `lhs` and `rhs` as unsigned integers of 4 bits and drive the relation flags: `f_le` is 1 exactly when lhs is less than or equal to rhs. `f_ge` is 1 exactly when lhs is greater than or equal to rhs. Worked example: lhs = 4'b1001 = 9, rhs = 4'b0010 = 2 -> f_le = 0, f_ge = 1.
