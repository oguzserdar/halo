Write a synthesizable Verilog module named `engine_7aa74a`.

Ports:
- input  [4:0]  lhs
- input  [4:0]  rhs
- output        less_eq
- output        greater
- output        greater_eq

Behaviour (purely combinational): compare `lhs` and `rhs` as unsigned 5-bit numbers. `less_eq` is 1 exactly when lhs is less than or equal to rhs. `greater` is 1 exactly when lhs is greater than rhs. `greater_eq` is 1 exactly when lhs is greater than or equal to rhs. Example: lhs = 5'b01111, rhs = 5'b10111 (15 and 23) gives less_eq = 1, greater = 0, greater_eq = 0.
