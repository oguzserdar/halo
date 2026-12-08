Write a synthesizable Verilog module named `cell_6e003a`.

Ports:
- input  [2:0]  lhs
- input  [2:0]  rhs
- output        f_eq
- output        f_gt
- output        f_ge

Behaviour (purely combinational): compare `lhs` and `rhs` as unsigned 3-bit numbers. `f_eq` is 1 exactly when lhs is equal to rhs. `f_gt` is 1 exactly when lhs is greater than rhs. `f_ge` is 1 exactly when lhs is greater than or equal to rhs. Example: lhs = 3'b101, rhs = 3'b001 (5 and 1) gives f_eq = 0, f_gt = 1, f_ge = 1.
