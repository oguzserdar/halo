Write a synthesizable Verilog module named `engine_444e32`.

Ports:
- input  [8:0]  x
- output [3:0]  n

Combinational logic only. Count the 0 bits in `x` and drive the count, an unsigned number between 0 and 9, on `n`. Worked example: x = 9'b111111011 -> n = 1.
