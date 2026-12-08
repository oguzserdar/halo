Write a synthesizable Verilog module named `cell_d067a8`.

Ports:
- input  [7:0]  lhs
- input  [7:0]  rhs
- output        f_lt
- output        f_ge

Combinational logic only. Interpret `lhs` and `rhs` as two's-complement signed integers of 8 bits and drive the relation flags: `f_lt` is 1 exactly when lhs is less than rhs. `f_ge` is 1 exactly when lhs is greater than or equal to rhs. Worked example: lhs = 8'b10000100 = -124, rhs = 8'b00110111 = 55 -> f_lt = 1, f_ge = 0.
