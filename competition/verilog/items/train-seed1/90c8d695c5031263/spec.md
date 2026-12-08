Write a synthesizable Verilog module named `unit_0cd16b`.

Ports:
- input  [6:0]  x
- input  [6:0]  y
- output        is_eq
- output        is_le

Combinational logic only. Interpret `x` and `y` as two's-complement signed integers of 7 bits and drive the relation flags: `is_eq` is 1 exactly when x is equal to y. `is_le` is 1 exactly when x is less than or equal to y. Worked example: x = 7'b0110100 = 52, y = 7'b1000111 = -57 -> is_eq = 0, is_le = 0.
