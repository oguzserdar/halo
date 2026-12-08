Write a synthesizable Verilog module named `core_f21d40`.

Ports:
- input  [10:0] x
- output [3:0]  y

Behaviour (purely combinational): `y` is the 4-bit field `x[5:2]`: `y[0]` is `x[2]` and `y[3]` is `x[5]`. Example: x = 11'b11000110110 gives y = 4'b1101.
