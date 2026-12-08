Write a synthesizable Verilog module named `cell_41a222`.

Ports:
- input  [8:0]  x
- output [1:0]  y

Behaviour (purely combinational): `y` is the 2-bit field `x[3:2]`: `y[0]` is `x[2]` and `y[1]` is `x[3]`. Example: x = 9'b101011011 gives y = 2'b10.
