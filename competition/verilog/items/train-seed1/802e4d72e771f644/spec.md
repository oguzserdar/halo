Write a synthesizable Verilog module named `stage_197d9c`.

Ports:
- input  [6:0]  lhs
- input  [6:0]  rhs
- output        less_eq
- output        greater_eq

Both inputs are 7-bit unsigned values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `less_eq` is 1 exactly when lhs is less than or equal to rhs. `greater_eq` is 1 exactly when lhs is greater than or equal to rhs. For instance, lhs = 7'b0010010 (18) and rhs = 7'b1111011 (123) produce less_eq = 1, greater_eq = 0.
