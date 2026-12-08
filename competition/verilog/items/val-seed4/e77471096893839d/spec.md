Write a synthesizable Verilog module named `logic_a4c8d2`.

Ports:
- input  [7:0]  x
- output [1:0]  y

Behaviour (purely combinational): `y` is the 2-bit field `x[6:5]`: `y[0]` is `x[5]` and `y[1]` is `x[6]`. Example: x = 8'b00011010 gives y = 2'b00.
