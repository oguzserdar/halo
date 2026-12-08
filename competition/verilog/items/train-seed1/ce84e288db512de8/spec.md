Write a synthesizable Verilog module named `unit_91d6e2`.

Ports:
- input  [2:0]  lhs
- input  [2:0]  rhs
- output        less
- output        less_eq
- output        greater_eq

Behaviour (purely combinational): compare `lhs` and `rhs` as unsigned 3-bit numbers. `less` is 1 exactly when lhs is less than rhs. `less_eq` is 1 exactly when lhs is less than or equal to rhs. `greater_eq` is 1 exactly when lhs is greater than or equal to rhs. Example: lhs = 3'b000, rhs = 3'b101 (0 and 5) gives less = 1, less_eq = 1, greater_eq = 0.
