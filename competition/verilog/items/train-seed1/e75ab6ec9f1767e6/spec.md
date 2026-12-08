Write a synthesizable Verilog module named `block_fe8f8f`.

Ports:
- input  [7:0]  lhs
- input  [7:0]  rhs
- output        equal
- output        greater
- output        greater_eq

Both inputs are 8-bit two's-complement signed values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `equal` is 1 exactly when lhs is equal to rhs. `greater` is 1 exactly when lhs is greater than rhs. `greater_eq` is 1 exactly when lhs is greater than or equal to rhs. For instance, lhs = 8'b01011010 (90) and rhs = 8'b11001100 (-52) produce equal = 0, greater = 1, greater_eq = 1.
