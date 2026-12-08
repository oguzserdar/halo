Write a synthesizable Verilog module named `path_90281e`.

Ports:
- input  [5:0]  x
- input  [5:0]  y
- output        le
- output        ge

Combinational logic only. Interpret `x` and `y` as unsigned integers of 6 bits and drive the relation flags: `le` is 1 exactly when x is less than or equal to y. `ge` is 1 exactly when x is greater than or equal to y. Worked example: x = 6'b000100 = 4, y = 6'b110000 = 48 -> le = 1, ge = 0.
