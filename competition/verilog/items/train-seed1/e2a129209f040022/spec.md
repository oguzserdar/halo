Write a synthesizable Verilog module named `cell_1a856a`.

Ports:
- input  [5:0]  a
- input  [5:0]  b
- output        less
- output        less_eq
- output        greater_eq

Behaviour (purely combinational): compare `a` and `b` as two's-complement signed 6-bit numbers. `less` is 1 exactly when a is less than b. `less_eq` is 1 exactly when a is less than or equal to b. `greater_eq` is 1 exactly when a is greater than or equal to b. Example: a = 6'b001100, b = 6'b100000 (12 and -32) gives less = 0, less_eq = 0, greater_eq = 1.
