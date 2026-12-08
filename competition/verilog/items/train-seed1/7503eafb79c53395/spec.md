Write a synthesizable Verilog module named `engine_094dc0`.

Ports:
- input  [8:0]  x
- output [3:0]  y

Combinational logic only. The 4-bit unsigned output `y` must hold the number of leading zeros of `x`: how many consecutive 0 bits there are starting from the most significant bit `x[8]` and going down before the first 1. When `x` is 0 the result is 9. Worked example: x = 9'b011111001 -> y = 1.
