Write a synthesizable Verilog module named `unit_8085c4`.

Ports:
- input  [9:0]  a
- output [3:0]  y

Combinational logic only. Count the 1 bits in `a` and drive the count, an unsigned number between 0 and 10, on `y`. Worked example: a = 10'b0100110000 -> y = 3.
