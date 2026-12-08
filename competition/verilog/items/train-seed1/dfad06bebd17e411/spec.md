Write a synthesizable Verilog module named `unit_a9aeac`.

Ports:
- input  [7:0]  lhs
- input  [7:0]  rhs
- output        less
- output        greater
- output        greater_eq

Both inputs are 8-bit two's-complement signed values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `less` is 1 exactly when lhs is less than rhs. `greater` is 1 exactly when lhs is greater than rhs. `greater_eq` is 1 exactly when lhs is greater than or equal to rhs. For instance, lhs = 8'b00001110 (14) and rhs = 8'b11100101 (-27) produce less = 0, greater = 1, greater_eq = 1.
