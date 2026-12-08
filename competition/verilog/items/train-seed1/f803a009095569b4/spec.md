Write a synthesizable Verilog module named `unit_edec86`.

Ports:
- input  [7:0]  x
- input  [7:0]  y
- output        greater
- output        greater_eq

Combinational logic only. Interpret `x` and `y` as two's-complement signed integers of 8 bits and drive the relation flags: `greater` is 1 exactly when x is greater than y. `greater_eq` is 1 exactly when x is greater than or equal to y. Worked example: x = 8'b01011001 = 89, y = 8'b11100000 = -32 -> greater = 1, greater_eq = 1.
