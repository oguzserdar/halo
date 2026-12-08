Write a synthesizable Verilog module named `cell_ce3dba`.

Ports:
- input  [8:0]  x
- output [3:0]  n

Combinational logic only. Count the 1 bits in `x` and drive the count, an unsigned number between 0 and 9, on `n`. Worked example: x = 9'b100000110 -> n = 3.
