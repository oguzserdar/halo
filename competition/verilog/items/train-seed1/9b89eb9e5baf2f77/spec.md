Write a synthesizable Verilog module named `engine_43dc04`.

Ports:
- input  [6:0]  lhs
- input  [6:0]  rhs
- output        is_ne
- output        is_lt
- output        is_gt

Behaviour (purely combinational): compare `lhs` and `rhs` as unsigned 7-bit numbers. `is_ne` is 1 exactly when lhs is not equal to rhs. `is_lt` is 1 exactly when lhs is less than rhs. `is_gt` is 1 exactly when lhs is greater than rhs. Example: lhs = 7'b1000010, rhs = 7'b0100110 (66 and 38) gives is_ne = 1, is_lt = 0, is_gt = 1.
