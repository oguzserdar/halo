Write a synthesizable Verilog module named `cell_33489c`.

Ports:
- input  [7:0]  x
- output [2:0]  y
- output        zero

Combinational logic only. The 3-bit unsigned output `y` must hold the bit index (0 = least significant) of the least significant 1 bit of `x`, from 0 to 7. When `x` is 0 there is no such bit and the result is 0. Also drive `zero` with 1 when `x` is 0 (every bit clear), and 0 otherwise. Worked example: x = 8'b01010000 -> y = 4.
