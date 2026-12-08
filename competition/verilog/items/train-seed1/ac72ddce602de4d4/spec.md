Write a synthesizable Verilog module named `logic_961661`.

Ports:
- input  [5:0]  x
- input  [5:0]  y
- output        equal
- output        less_eq
- output        greater_eq

Combinational logic only. Interpret `x` and `y` as unsigned integers of 6 bits and drive the relation flags: `equal` is 1 exactly when x is equal to y. `less_eq` is 1 exactly when x is less than or equal to y. `greater_eq` is 1 exactly when x is greater than or equal to y. Worked example: x = 6'b001010 = 10, y = 6'b100110 = 38 -> equal = 0, less_eq = 1, greater_eq = 0.
