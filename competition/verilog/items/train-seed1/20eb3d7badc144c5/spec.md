Write a synthesizable Verilog module named `path_a6174a`.

Ports:
- input  [4:0]  x
- output [2:0]  y
- output        zero

Combinational logic only. The 3-bit unsigned output `y` must hold the bit index (0 = least significant) of the most significant 1 bit of `x`, from 0 to 4. When `x` is 0 there is no such bit and the result is 0. Also drive `zero` with 1 when `x` is 0 (every bit clear), and 0 otherwise. Worked example: x = 5'b00101 -> y = 2.
