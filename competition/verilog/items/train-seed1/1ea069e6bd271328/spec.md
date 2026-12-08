Write a synthesizable Verilog module named `cell_006e08`.

Ports:
- input  [4:0]  x
- input  [4:0]  y
- output        less_eq
- output        greater
- output        greater_eq

Combinational logic only. Interpret `x` and `y` as two's-complement signed integers of 5 bits and drive the relation flags: `less_eq` is 1 exactly when x is less than or equal to y. `greater` is 1 exactly when x is greater than y. `greater_eq` is 1 exactly when x is greater than or equal to y. Worked example: x = 5'b01001 = 9, y = 5'b10011 = -13 -> less_eq = 0, greater = 1, greater_eq = 1.
