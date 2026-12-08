Write a synthesizable Verilog module named `unit_b242c9`.

Ports:
- input  [4:0]  x
- input  [4:0]  y
- output        differ
- output        greater_eq

Behaviour (purely combinational): compare `x` and `y` as two's-complement signed 5-bit numbers. `differ` is 1 exactly when x is not equal to y. `greater_eq` is 1 exactly when x is greater than or equal to y. Example: x = 5'b01000, y = 5'b10010 (8 and -14) gives differ = 1, greater_eq = 1.
