Write a synthesizable Verilog module named `cell_3b1b54`.

Ports:
- input  [7:0]  x
- input  [7:0]  y
- output        eq
- output        ge

Behaviour (purely combinational): compare `x` and `y` as two's-complement signed 8-bit numbers. `eq` is 1 exactly when x is equal to y. `ge` is 1 exactly when x is greater than or equal to y. Example: x = 8'b11111010, y = 8'b01110101 (-6 and 117) gives eq = 0, ge = 0.
