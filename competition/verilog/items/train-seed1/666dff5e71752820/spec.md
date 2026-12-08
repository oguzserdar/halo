Write a synthesizable Verilog module named `logic_91a1fa`.

Ports:
- input  [3:0]  a
- input  [3:0]  b
- output        differ
- output        less
- output        less_eq

Combinational logic only. Interpret `a` and `b` as two's-complement signed integers of 4 bits and drive the relation flags: `differ` is 1 exactly when a is not equal to b. `less` is 1 exactly when a is less than b. `less_eq` is 1 exactly when a is less than or equal to b. Worked example: a = 4'b0010 = 2, b = 4'b1011 = -5 -> differ = 1, less = 0, less_eq = 0.
